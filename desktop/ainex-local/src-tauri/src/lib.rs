use serde::{Deserialize, Serialize};
use std::fs::{create_dir_all, OpenOptions};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};
use tauri::{command, generate_context, AppHandle, Manager, RunEvent, State};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;
use std::os::windows::io::AsRawHandle;

#[cfg(target_os = "windows")]
use windows::Win32::Foundation::{CloseHandle, HANDLE};
#[cfg(target_os = "windows")]
use windows::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, SetInformationJobObject,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
};

struct BackendState {
  child: Mutex<Option<Child>>,
  session_token: Mutex<Option<String>>,
  #[cfg(target_os = "windows")]
  job_handle: Mutex<Option<isize>>, // HANDLE as isize for Send + Sync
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

enum HealthProbe {
  Healthy(serde_json::Value),
  HttpError(u16),
  Unavailable(String),
  InvalidResponse(String),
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
      if dir
        .join("core")
        .join("ainex-core")
        .join("src")
        .join("ainex_core")
        .join("bot.py")
        .exists()
      {
        return Some(dir.to_path_buf());
      }
      cur = dir.parent();
    }
  }
  None
}

fn python_is_usable(path: &Path) -> Result<(), String> {
  let mut command = Command::new(path);
  command
    .arg("--version")
    .stdout(Stdio::null())
    .stderr(Stdio::null());

  #[cfg(target_os = "windows")]
  {
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    command.creation_flags(CREATE_NO_WINDOW);
  }

  let output = command
    .status()
    .map_err(|err| format!("{}: {err}", path.display()))?;
  if output.success() {
    Ok(())
  } else {
    Err(format!(
      "{}: --version terminou com {output}",
      path.display()
    ))
  }
}

fn resolve_python(project_root: &Path) -> Result<PathBuf, String> {
  #[cfg(target_os = "windows")]
  let candidates = [
    project_root
      .join(".venv")
      .join("Scripts")
      .join("python.exe"),
    project_root
      .join("core")
      .join("ainex-core")
      .join(".venv")
      .join("Scripts")
      .join("python.exe"),
  ];
  #[cfg(not(target_os = "windows"))]
  let candidates = [
    project_root.join(".venv").join("bin").join("python"),
    project_root
      .join("core")
      .join("ainex-core")
      .join(".venv")
      .join("bin")
      .join("python"),
  ];

  let mut errors = Vec::new();
  for candidate in candidates {
    if candidate.exists() {
      match python_is_usable(&candidate) {
        Ok(()) => return Ok(candidate),
        Err(err) => errors.push(err),
      }
    }
  }

  let path_python = PathBuf::from("python");
  match python_is_usable(&path_python) {
    Ok(()) => Ok(path_python),
    Err(err) => {
      errors.push(err);
      Err(format!(
        "Nenhum interpretador Python inicializável foi encontrado. Verifique o ambiente virtual recomendado na raiz do projeto e o PATH. Detalhes: {}",
        errors.join("; ")
      ))
    }
  }
}

fn parse_health_response(response: &str) -> HealthProbe {
  let Some((headers, body)) = response.split_once("\r\n\r\n") else {
    return HealthProbe::InvalidResponse("resposta HTTP sem separador de cabeçalhos".to_string());
  };
  let Some(status) = headers
    .lines()
    .next()
    .and_then(|line| line.split_whitespace().nth(1))
    .and_then(|value| value.parse::<u16>().ok())
  else {
    return HealthProbe::InvalidResponse("status HTTP inválido".to_string());
  };
  if status != 200 {
    return HealthProbe::HttpError(status);
  }
  match serde_json::from_str(body.trim()) {
    Ok(value) => HealthProbe::Healthy(value),
    Err(err) => HealthProbe::InvalidResponse(format!("JSON de health inválido: {err}")),
  }
}

fn fetch_backend_health(token: Option<&str>) -> HealthProbe {
  let addr: SocketAddr = match "127.0.0.1:7860".parse() {
    Ok(addr) => addr,
    Err(err) => return HealthProbe::Unavailable(err.to_string()),
  };
  let mut stream = match TcpStream::connect_timeout(&addr, Duration::from_millis(800)) {
    Ok(stream) => stream,
    Err(err) => return HealthProbe::Unavailable(err.to_string()),
  };
  if let Err(err) = stream.set_read_timeout(Some(Duration::from_millis(1200))) {
    return HealthProbe::Unavailable(err.to_string());
  }
  let auth = token
    .map(|value| format!("X-Ainex-Session: {value}\r\n"))
    .unwrap_or_default();
  let req =
    format!("GET /health HTTP/1.1\r\nHost: 127.0.0.1:7860\r\n{auth}Connection: close\r\n\r\n");
  if let Err(err) = stream.write_all(req.as_bytes()) {
    return HealthProbe::Unavailable(err.to_string());
  }

  let mut response = String::new();
  if let Err(err) = stream.read_to_string(&mut response) {
    return HealthProbe::Unavailable(err.to_string());
  }
  parse_health_response(&response)
}

fn health_payload(probe: HealthProbe) -> serde_json::Value {
  match probe {
    HealthProbe::Healthy(value) => value,
    HealthProbe::HttpError(401) => serde_json::json!({
     "status": "unauthorized",
     "detail": "A porta 7860 respondeu, mas a sessão Tauri não corresponde à instância do backend."
    }),
    HealthProbe::HttpError(503) => serde_json::json!({
     "status": "unavailable",
     "detail": "O backend respondeu, mas não recebeu um token de sessão."
    }),
    HealthProbe::HttpError(status) => serde_json::json!({
     "status": "error",
     "detail": format!("O backend respondeu com HTTP {status} no health check.")
    }),
    HealthProbe::Unavailable(detail) => serde_json::json!({
     "status": "offline",
     "detail": format!("Nenhum backend respondeu em 127.0.0.1:7860: {detail}")
    }),
    HealthProbe::InvalidResponse(detail) => serde_json::json!({
     "status": "error",
     "detail": detail
    }),
  }
}

fn health_status(token: Option<&str>) -> serde_json::Value {
  health_payload(fetch_backend_health(token))
}

#[cfg(target_os = "windows")]
fn create_job_object() -> Result<isize, String> {
    let job = unsafe { CreateJobObjectW(std::ptr::null_mut(), std::ptr::null()) };
    if job.is_null() {
        return Err("Falha ao criar Job Object".to_string());
    }

    let mut info: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = unsafe { std::mem::zeroed() };
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;

    let result = unsafe {
        SetInformationJobObject(
            job,
            windows::Win32::System::JobObjects::JobObjectExtendedLimitInformation,
            &info as *const _ as *const std::ffi::c_void,
            std::mem::size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
        )
    };

    if result == 0 {
        unsafe { CloseHandle(job) };
        return Err("Falha ao configurar Job Object".to_string());
    }

    Ok(job as isize)
}

#[cfg(target_os = "windows")]
fn assign_process_to_job(job: isize, process_handle: isize) -> Result<(), String> {
    let result = unsafe { AssignProcessToJobObject(job as HANDLE, process_handle as HANDLE) };
    if result == 0 {
        return Err("Falha ao atribuir processo ao Job Object".to_string());
    }
    Ok(())
}

fn terminate_backend(
    child: &mut Option<Child>,
    #[cfg(target_os = "windows")] job_handle: &mut Option<isize>,
) -> Result<(), String> {
    if let Some(process) = child.as_mut() {
        match process
            .try_wait()
            .map_err(|err| format!("falha ao verificar backend: {err}"))?
        {
            Some(_) => {}
            None => {
                process
                    .kill()
                    .map_err(|err| format!("falha ao encerrar backend: {err}"))?;
                process
                    .wait()
                    .map_err(|err| format!("falha ao aguardar encerramento do backend: {err}"))?;
            }
        }
        *child = None;
    }

    #[cfg(target_os = "windows")]
    {
        if let Some(job) = job_handle.take() {
            unsafe { CloseHandle(job as HANDLE) };
        }
    }

    Ok(())
}

fn wait_for_backend(
    child: &mut Option<Child>,
    token: &str,
    log_path: &Path,
    #[cfg(target_os = "windows")] job_handle: &mut Option<HANDLE>,
) -> Result<(), String> {
    let deadline = Instant::now() + Duration::from_secs(20);
    loop {
        match fetch_backend_health(Some(token)) {
            HealthProbe::Healthy(_) => return Ok(()),
            HealthProbe::HttpError(status) => {
                #[cfg(target_os = "windows")]
                {
                    terminate_backend(child, job_handle)?;
                }
                #[cfg(not(target_os = "windows"))]
                {
                    terminate_backend(child)?;
                }
                return Err(format!(
                    "A porta 7860 respondeu com HTTP {status}, mas não aceitou a sessão deste Tauri. Pode haver uma instância antiga ou outro serviço ocupando a porta. Feche a instância anterior e tente novamente."
                ));
            }
            HealthProbe::InvalidResponse(detail) => {
                #[cfg(target_os = "windows")]
                {
                    terminate_backend(child, job_handle)?;
                }
                #[cfg(not(target_os = "windows"))]
                {
                    terminate_backend(child)?;
                }
                return Err(format!("Resposta inválida do backend: {detail}"));
            }
            HealthProbe::Unavailable(_) => {
                if let Some(process) = child.as_mut() {
                    match process.try_wait() {
                        Ok(Some(status)) => {
                            *child = None;
                            return Err(format!(
                                "O processo Python encerrou antes de ficar pronto ({status}). Consulte o log: {}",
                                log_path.display()
                            ));
                        }
                        Ok(None) => {}
                        Err(err) => {
                            #[cfg(target_os = "windows")]
                            {
                                terminate_backend(child, job_handle)?;
                            }
                            #[cfg(not(target_os = "windows"))]
                            {
                                terminate_backend(child)?;
                            }
                            return Err(format!("falha ao verificar o processo Python: {err}"));
                        }
                    }
                }
            }
        }

        if Instant::now() >= deadline {
            #[cfg(target_os = "windows")]
            {
                terminate_backend(child, job_handle)?;
            }
            #[cfg(not(target_os = "windows"))]
            {
                terminate_backend(child)?;
            }
            return Err(format!(
                "Tempo esgotado aguardando o backend em 127.0.0.1:7860. Consulte o log: {}",
                log_path.display()
            ));
        }
        thread::sleep(Duration::from_millis(250));
    }
}

fn backend_http_request(token: &str, request: BackendRequest) -> Result<BackendResponse, String> {
  let allowed_path = request.path.starts_with("/memories")
    || request.path == "/chat/text"
    || request.path == "/rtvi/signal"
    || request.path == "/health";
  if !allowed_path || !matches!(request.method.as_str(), "GET" | "POST" | "PUT" | "DELETE") {
    return Err("rota ou método não permitido".to_string());
  }
  let body = request.body.unwrap_or_default();
  let addr: SocketAddr = "127.0.0.1:7860"
    .parse::<SocketAddr>()
    .map_err(|err| err.to_string())?;
  let mut stream = TcpStream::connect_timeout(&addr, Duration::from_secs(2))
    .map_err(|err| format!("backend indisponível: {err}"))?;
  stream
    .set_read_timeout(Some(Duration::from_secs(30)))
    .map_err(|err| err.to_string())?;
  let req = format!(
  "{} {} HTTP/1.1\r\nHost: 127.0.0.1:7860\r\nX-Ainex-Session: {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
  request.method, request.path, token, body.as_bytes().len(), body
 );
  stream
    .write_all(req.as_bytes())
    .map_err(|err| err.to_string())?;
  let mut response = String::new();
  stream
    .read_to_string(&mut response)
    .map_err(|err| err.to_string())?;
  let status = response
    .split_whitespace()
    .nth(1)
    .and_then(|value| value.parse::<u16>().ok())
    .ok_or_else(|| "resposta HTTP inválida".to_string())?;
  let response_body = response.split("\r\n\r\n").nth(1).unwrap_or("").to_string();
  Ok(BackendResponse {
    status,
    body: response_body,
  })
}

fn start_backend_process(app: AppHandle) -> Result<String, String> {
  let state = app.state::<BackendState>();
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;
  let existing_token = state
    .session_token
    .lock()
    .map_err(|err| err.to_string())?
    .clone();
  if let Some(token) = existing_token.as_deref() {
    if matches!(fetch_backend_health(Some(token)), HealthProbe::Healthy(_)) {
      return Ok("backend já está em execução".to_string());
    }
  }

  if let Some(child) = child_guard.as_mut() {
    match child
      .try_wait()
      .map_err(|err| format!("falha ao verificar backend: {err}"))?
    {
      None => {
        let token = existing_token
          .as_deref()
          .ok_or_else(|| "processo backend ativo sem token de sessão Tauri".to_string())?;
        let log_path = app
          .path()
          .app_local_data_dir()
          .map_err(|err| format!("diretório de logs indisponível: {err}"))?
          .join("logs")
          .join("backend.log");
        #[cfg(target_os = "windows")]
        {
            let mut job_guard = state.job_handle.lock().map_err(|e| e.to_string())?;
            let startup_result = wait_for_backend(&mut child_guard, token, &log_path, &mut job_guard);
            if startup_result.is_err() {
                *state.session_token.lock().map_err(|err| err.to_string())? = None;
            }
            startup_result?;
        }
        #[cfg(not(target_os = "windows"))]
        {
            let startup_result = wait_for_backend(&mut child_guard, token, &log_path);
            if startup_result.is_err() {
                *state.session_token.lock().map_err(|err| err.to_string())? = None;
            }
            startup_result?;
        }
        return Ok("backend já está em execução".to_string());
      }
      Some(_) => {
        *child_guard = None;
        *state.session_token.lock().map_err(|err| err.to_string())? = None;
      }
    }
  }

  match fetch_backend_health(None) {
    HealthProbe::Unavailable(_) => {}
    HealthProbe::Healthy(_) => {
      // Backend já responde (ex.: iniciado por instância anterior com AINEX_DEV=1).
      // Adotamos a instância existente: geramos um novo token de sessão Tauri e
      // seguimos, já que em modo dev o backend não valida o token.
      let token = new_session_token()?;
      *state.session_token.lock().map_err(|err| err.to_string())? = Some(token.clone());
      return Ok("backend já está em execução".to_string());
    }
    HealthProbe::HttpError(_) => {
      return Err(
    "Um serviço já responde na porta 7860, mas não aceita a sessão desta janela. Feche a instância AINEX anterior antes de iniciar outra."
     .to_string(),
   );
    }
    HealthProbe::InvalidResponse(detail) => {
      return Err(format!(
        "A porta 7860 respondeu de forma inválida: {detail}"
      ));
    }
  }

  let project_root =
    find_project_root().ok_or_else(|| "diretório core/ainex-core não encontrado".to_string())?;
  let python_bin = resolve_python(&project_root)?;
  let python_src = project_root.join("core").join("ainex-core").join("src");
  let token = new_session_token()?;
  let log_dir = app
    .path()
    .app_local_data_dir()
    .map_err(|err| format!("diretório de logs indisponível: {err}"))?
    .join("logs");
  create_dir_all(&log_dir).map_err(|err| format!("falha ao criar diretório de logs: {err}"))?;
  let log_file = OpenOptions::new()
    .create(true)
    .append(true)
    .open(log_dir.join("backend.log"))
    .map_err(|err| format!("falha ao abrir backend.log: {err}"))?;
  let error_file = log_file
    .try_clone()
    .map_err(|err| format!("falha ao duplicar backend.log: {err}"))?;

  let mut cmd = Command::new(&python_bin);
  cmd.args(["-m", "ainex_core.bot", "--server"]);
  cmd.current_dir(&project_root);
  cmd.env("PYTHONPATH", &python_src);
  cmd.env("AINEX_SESSION_TOKEN", &token);
  cmd.env("PYTHONUNBUFFERED", "1");

  if let Ok(nvidia_key) = std::env::var("NVIDIA_API_KEY") {
    cmd.env("NVIDIA_API_KEY", &nvidia_key);
  }

  cmd.stdout(Stdio::from(log_file));
  cmd.stderr(Stdio::from(error_file));

  #[cfg(target_os = "windows")]
  {
    const CREATE_NO_WINDOW: u32 = 0x08000000;
    cmd.creation_flags(CREATE_NO_WINDOW);
  }

  let child = cmd.spawn().map_err(|e| {
    format!(
      "falha ao iniciar backend Python ({}): {}",
      python_bin.display(),
      e
    )
  })?;

  #[cfg(target_os = "windows")]
  {
    let mut job_guard = state.job_handle.lock().map_err(|e| e.to_string())?;
    let job = create_job_object()?;
    let process_handle = child.as_raw_handle() as HANDLE;
    assign_process_to_job(job, process_handle)?;
    *job_guard = Some(job);
  }

  *child_guard = Some(child);
  *state.session_token.lock().map_err(|err| err.to_string())? = Some(token.clone());
  #[cfg(target_os = "windows")]
  {
      let mut job_guard = state.job_handle.lock().map_err(|e| e.to_string())?;
      let startup_result = wait_for_backend(&mut child_guard, &token, &log_dir.join("backend.log"), &mut job_guard);
      if startup_result.is_err() {
          *state.session_token.lock().map_err(|err| err.to_string())? = None;
          if let Some(job) = job_guard.take() {
              unsafe { CloseHandle(job) };
          }
      }
      startup_result?;
  }
  #[cfg(not(target_os = "windows"))]
  {
      let startup_result = wait_for_backend(&mut child_guard, &token, &log_dir.join("backend.log"));
      if startup_result.is_err() {
          *state.session_token.lock().map_err(|err| err.to_string())? = None;
      }
      startup_result?;
  }
  Ok("backend iniciado com sucesso".to_string())
}

#[command]
async fn start_backend(app: AppHandle) -> Result<String, String> {
  tauri::async_runtime::spawn_blocking(move || start_backend_process(app))
    .await
    .map_err(|err| format!("falha na tarefa de inicialização do backend: {err}"))?
}

#[command]
async fn stop_backend(state: State<'_, BackendState>) -> Result<String, String> {
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;
  let was_running = child_guard.is_some();
  #[cfg(target_os = "windows")]
  {
    let mut job_guard = state.job_handle.lock().map_err(|e| e.to_string())?;
    terminate_backend(&mut child_guard, &mut job_guard)?;
  }
  #[cfg(not(target_os = "windows"))]
  {
    terminate_backend(&mut child_guard)?;
  }
  *state.session_token.lock().map_err(|err| err.to_string())? = None;
  if was_running {
    Ok("backend encerrado com sucesso".to_string())
  } else {
    Ok("backend não estava em execução".to_string())
  }
}

#[command]
async fn health_check(state: State<'_, BackendState>) -> Result<serde_json::Value, String> {
  let token = state
    .session_token
    .lock()
    .map_err(|err| err.to_string())?
    .clone();
  Ok(health_status(token.as_deref()))
}

#[command]
async fn backend_request(
  state: State<'_, BackendState>,
  request: BackendRequest,
) -> Result<BackendResponse, String> {
  let token = state
    .session_token
    .lock()
    .map_err(|err| err.to_string())?
    .clone()
    .ok_or_else(|| "backend não possui sessão ativa".to_string())?;
  backend_http_request(&token, request)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  let app = tauri::Builder::default()
    .manage(BackendState {
      child: Mutex::new(None),
      session_token: Mutex::new(None),
      #[cfg(target_os = "windows")]
      job_handle: Mutex::new(None),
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
    .invoke_handler(tauri::generate_handler![
      start_backend,
      stop_backend,
      health_check,
      backend_request
    ])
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
      #[cfg(target_os = "windows")]
      {
        if let Ok(mut job_guard) = state.job_handle.lock() {
          if let Some(job) = job_guard.take() {
            unsafe { CloseHandle(job) };
          }
        }
      }
      if let Ok(mut token) = state.session_token.lock() {
        *token = None;
      };
    }
  });
}

#[cfg(test)]
mod tests {
  use super::{health_payload, parse_health_response, HealthProbe};

  #[test]
  fn health_probe_accepts_valid_health_json() {
    let response = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{\"status\":\"ok\",\"provider_configured\":true}";
    match parse_health_response(response) {
      HealthProbe::Healthy(value) => {
        assert_eq!(value["status"], "ok");
        assert_eq!(value["provider_configured"], true);
      }
      _ => panic!("health válido deve ser reconhecido como online"),
    }
  }

  #[test]
  fn health_probe_distinguishes_invalid_session() {
    let response = "HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\n\r\n";
    let probe = parse_health_response(response);
    assert!(matches!(&probe, HealthProbe::HttpError(401)));
    let payload = health_payload(probe);
    assert_eq!(payload["status"], "unauthorized");
    assert!(payload.get("provider_configured").is_none());
  }

  #[test]
  fn health_probe_rejects_malformed_response() {
    assert!(matches!(
      parse_health_response("resposta inválida"),
      HealthProbe::InvalidResponse(_)
    ));
  }
}
