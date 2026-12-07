use std::fs::{create_dir_all, OpenOptions};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;
use serde::{Deserialize, Serialize};
use tauri::{command, generate_context, AppHandle, Manager, RunEvent, State};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

struct BackendState {
  child: Mutex<Option<Child>>,
  session_token: Mutex<Option<String>>,
}

#[derive(Debug, Deserialize)]
struct BackendRequest {
  method: String,
  path: String,
  body: Option<String>,
}

#[derive(Debug, Serialize)]
struct BackendResponse {
  status: u16,
  body: String,
}

fn new_session_token() -> Result<String, String> {
  let mut bytes = [0u8; 32];
  getrandom::fill(&mut bytes).map_err(|err| format!("falha ao gerar token de sessão: {err}"))?;
  Ok(hex::encode(bytes))
}

fn find_project_root() -> Option<PathBuf> {
  let mut candidates: Vec<PathBuf> = Vec::new();
  if let Ok(cwd) = std::env::current_dir() {
    candidates.push(cwd);
  }
  if let Ok(exe) = std::env::current_exe() {
    if let Some(dir) = exe.parent() {
      candidates.push(dir.to_path_buf());
    }
  }
  if let Some(manifest_dir) = option_env!("CARGO_MANIFEST_DIR") {
    candidates.push(PathBuf::from(manifest_dir));
  }

  for start in candidates {
    let mut cur: Option<&Path> = Some(start.as_path());
    while let Some(dir) = cur {
      if dir.join("core").join("ainex-core").join("src").join("ainex_core").join("bot.py").exists() {
        return Some(dir.to_path_buf());
      }
      cur = dir.parent();
    }
  }
  None
}

fn resolve_python(project_root: &Path) -> PathBuf {
  #[cfg(target_os = "windows")]
  let candidates = [
    project_root.join("core").join("ainex-core").join(".venv").join("Scripts").join("python.exe"),
    project_root.join(".venv").join("Scripts").join("python.exe"),
  ];
  #[cfg(not(target_os = "windows"))]
  let candidates = [
    project_root.join("core").join("ainex-core").join(".venv").join("bin").join("python"),
    project_root.join(".venv").join("bin").join("python"),
  ];

  for candidate in candidates {
    if candidate.exists() {
      return candidate;
    }
  }
  PathBuf::from("python")
}

fn fetch_backend_health(token: Option<&str>) -> Option<serde_json::Value> {
  let addr: SocketAddr = "127.0.0.1:7860".parse::<SocketAddr>().ok()?;
  let mut stream = TcpStream::connect_timeout(&addr, Duration::from_millis(800)).ok()?;
  let _ = stream.set_read_timeout(Some(Duration::from_millis(1200)));
  let auth = token.map(|value| format!("X-Ainex-Session: {value}\r\n")).unwrap_or_default();
  let req = format!("GET /health HTTP/1.1\r\nHost: 127.0.0.1:7860\r\n{auth}Connection: close\r\n\r\n");
  stream.write_all(req.as_bytes()).ok()?;

  let mut response = String::new();
  stream.read_to_string(&mut response).ok()?;
  let status_line = response.lines().next().unwrap_or("");
  let is_ok = status_line.contains(" 200 ");
  let body = response.split("\r\n\r\n").nth(1)?;
  if is_ok {
    serde_json::from_str(body.trim()).ok()
  } else {
    None
  }
}

fn backend_http_request(token: &str, request: BackendRequest) -> Result<BackendResponse, String> {
  let allowed_path = request.path.starts_with("/memories")
    || request.path == "/chat/text"
    || request.path == "/rtvi/signal";
  if !allowed_path || !matches!(request.method.as_str(), "GET" | "POST" | "PUT" | "DELETE") {
    return Err("rota ou método não permitido".to_string());
  }
  let body = request.body.unwrap_or_default();
  let addr: SocketAddr = "127.0.0.1:7860".parse::<SocketAddr>().map_err(|err| err.to_string())?;
  let mut stream = TcpStream::connect_timeout(&addr, Duration::from_secs(2))
    .map_err(|err| format!("backend indisponível: {err}"))?;
  stream.set_read_timeout(Some(Duration::from_secs(30))).map_err(|err| err.to_string())?;
  let req = format!(
    "{} {} HTTP/1.1\r\nHost: 127.0.0.1:7860\r\nX-Ainex-Session: {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
    request.method, request.path, token, body.as_bytes().len(), body
  );
  stream.write_all(req.as_bytes()).map_err(|err| err.to_string())?;
  let mut response = String::new();
  stream.read_to_string(&mut response).map_err(|err| err.to_string())?;
  let status = response.split_whitespace().nth(1).and_then(|value| value.parse::<u16>().ok()).ok_or_else(|| "resposta HTTP inválida".to_string())?;
  let response_body = response.split("\r\n\r\n").nth(1).unwrap_or("").to_string();
  Ok(BackendResponse { status, body: response_body })
}

#[command]
async fn start_backend(app: AppHandle, state: State<'_, BackendState>) -> Result<String, String> {
  let existing_token = state.session_token.lock().map_err(|err| err.to_string())?.clone();
  if fetch_backend_health(existing_token.as_deref()).is_some() {
    return Ok("backend já está em execução".to_string());
  }

  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;
  if let Some(child) = child_guard.as_mut() {
    if let Ok(None) = child.try_wait() {
      return Ok("backend já está em execução".to_string());
    }
    *child_guard = None;
  }

  let project_root = find_project_root()
    .ok_or_else(|| "diretório core/ainex-core não encontrado".to_string())?;
  let python_bin = resolve_python(&project_root);
  let python_src = project_root.join("core").join("ainex-core").join("src");
  let token = new_session_token()?;
  let log_dir = app.path().app_local_data_dir().map_err(|err| format!("diretório de logs indisponível: {err}"))?.join("logs");
  create_dir_all(&log_dir).map_err(|err| format!("falha ao criar diretório de logs: {err}"))?;
  let log_file = OpenOptions::new().create(true).append(true).open(log_dir.join("backend.log")).map_err(|err| format!("falha ao abrir backend.log: {err}"))?;
  let error_file = log_file.try_clone().map_err(|err| format!("falha ao duplicar backend.log: {err}"))?;

  let mut cmd = Command::new(&python_bin);
  cmd
    .args(["-m", "ainex_core.bot", "--server"])
    .current_dir(&project_root)
    .env("PYTHONPATH", &python_src)
    .env("AINEX_SESSION_TOKEN", &token)
    .env("PYTHONUNBUFFERED", "1")
    .stdout(Stdio::from(log_file))
    .stderr(Stdio::from(error_file));

  #[cfg(target_os = "windows")]
  {
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    cmd.creation_flags(CREATE_NO_WINDOW);
  }

  let child = cmd
    .spawn()
    .map_err(|e| format!("falha ao iniciar backend Python ({}): {}", python_bin.display(), e))?;

  *child_guard = Some(child);
  *state.session_token.lock().map_err(|err| err.to_string())? = Some(token);
  Ok("backend iniciado com sucesso".to_string())
}

#[command]
async fn stop_backend(state: State<'_, BackendState>) -> Result<String, String> {
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;
  if let Some(mut child) = child_guard.take() {
    let _ = child.kill();
    let _ = child.wait();
    *state.session_token.lock().map_err(|err| err.to_string())? = None;
    Ok("backend encerrado com sucesso".to_string())
  } else {
    Ok("backend não estava em execução".to_string())
  }
}

#[command]
async fn health_check(state: State<'_, BackendState>) -> Result<serde_json::Value, String> {
  let token = state.session_token.lock().map_err(|err| err.to_string())?.clone();
  match fetch_backend_health(token.as_deref()) {
    Some(val) => Ok(val),
    None => Ok(serde_json::json!({
      "status": "offline",
      "provider_configured": false
    })),
  }
}

#[command]
async fn backend_request(state: State<'_, BackendState>, request: BackendRequest) -> Result<BackendResponse, String> {
  let token = state.session_token.lock().map_err(|err| err.to_string())?.clone().ok_or_else(|| "backend não possui sessão ativa".to_string())?;
  backend_http_request(&token, request)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  let app = tauri::Builder::default()
    .manage(BackendState {
      child: Mutex::new(None),
      session_token: Mutex::new(None),
    })
    .setup(|app| {
      if cfg!(debug_assertions) {
        app.handle().plugin(
          tauri_plugin_log::Builder::default()
            .level(log::LevelFilter::Info)
            .build(),
        )?;
      }
      Ok(())
    })
    .invoke_handler(tauri::generate_handler![start_backend, stop_backend, health_check, backend_request])
    .build(generate_context!())
    .expect("error while building tauri application");

  app.run(|app_handle, event| {
    if let RunEvent::Exit = event {
      let state = app_handle.state::<BackendState>();
      if let Ok(mut guard) = state.child.lock() {
        if let Some(mut child) = guard.take() {
          let _ = child.kill();
          let _ = child.wait();
        }
      }
      if let Ok(mut token) = state.session_token.lock() {
        *token = None;
      };
    }
  });
}
