use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;
use tauri::{command, generate_context, Manager, RunEvent, State};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

struct BackendState {
  child: Mutex<Option<Child>>,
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
  let venv_python = project_root.join(".venv").join("Scripts").join("python.exe");
  #[cfg(not(target_os = "windows"))]
  let venv_python = project_root.join(".venv").join("bin").join("python");

  if venv_python.exists() {
    return venv_python;
  }
  PathBuf::from("python")
}

fn fetch_backend_health() -> Option<serde_json::Value> {
  let addr: SocketAddr = "127.0.0.1:7860".parse().ok()?;
  let mut stream = TcpStream::connect_timeout(&addr, Duration::from_millis(800)).ok()?;
  let _ = stream.set_read_timeout(Some(Duration::from_millis(1200)));
  let req = "GET /health HTTP/1.1\r\nHost: 127.0.0.1:7860\r\nConnection: close\r\n\r\n";
  stream.write_all(req.as_bytes()).ok()?;

  let mut response = String::new();
  stream.read_to_string(&mut response).ok()?;
  let body = response.split("\r\n\r\n").nth(1)?;
  serde_json::from_str(body.trim()).ok()
}

#[command]
async fn start_backend(state: State<'_, BackendState>) -> Result<String, String> {
  if fetch_backend_health().is_some() {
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

  let mut cmd = Command::new(&python_bin);
  cmd
    .args(["-m", "ainex_core.bot", "--server"])
    .current_dir(&project_root)
    .env("PYTHONPATH", &python_src)
    .stdin(Stdio::null())
    .stdout(Stdio::null())
    .stderr(Stdio::null());

  #[cfg(target_os = "windows")]
  {
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    cmd.creation_flags(CREATE_NO_WINDOW);
  }

  let child = cmd
    .spawn()
    .map_err(|e| format!("falha ao iniciar backend Python ({}): {}", python_bin.display(), e))?;

  *child_guard = Some(child);
  Ok("backend iniciado com sucesso".to_string())
}

#[command]
async fn stop_backend(state: State<'_, BackendState>) -> Result<String, String> {
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;
  if let Some(mut child) = child_guard.take() {
    let _ = child.kill();
    let _ = child.wait();
    Ok("backend encerrado com sucesso".to_string())
  } else {
    Ok("backend não estava em execução".to_string())
  }
}

#[command]
async fn health_check() -> Result<serde_json::Value, String> {
  match fetch_backend_health() {
    Some(val) => Ok(val),
    None => Ok(serde_json::json!({
      "status": "offline",
      "provider_configured": false
    })),
  }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  let app = tauri::Builder::default()
    .plugin(tauri_plugin_shell::init())
    .manage(BackendState {
      child: Mutex::new(None),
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
    .invoke_handler(tauri::generate_handler![start_backend, stop_backend, health_check])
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
      };
    }
  });
}
