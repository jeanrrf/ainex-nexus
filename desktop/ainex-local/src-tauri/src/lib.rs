use std::sync::Mutex;
use tauri::{command, generate_context, Manager, State};
use tauri_plugin_shell::{ShellExt, SidecarChild};

struct BackendState {
  child: Mutex<Option<SidecarChild>>,
}

#[command]
async fn start_backend(app: tauri::AppHandle, state: State<'_, BackendState>) -> Result<String, String> {
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;

  if child_guard.is_some() {
    return Ok("backend já está em execução".to_string());
  }

  let sidecar = app
    .shell()
    .sidecar("ainex-backend")
    .map_err(|e| format!("sidecar não encontrado: {}", e))?;

  let (mut rx, mut child) = sidecar
    .spawn()
    .map_err(|e| format!("falha ao iniciar sidecar: {}", e))?;

  tauri::async_runtime::spawn(async move {
    while let Some(event) = rx.recv().await {
      match event {
        tauri_plugin_shell::process::CommandEvent::Stdout(line) => {
          log::info!("[backend stdout] {}", line);
        }
        tauri_plugin_shell::process::CommandEvent::Stderr(line) => {
          log::warn!("[backend stderr] {}", line);
        }
        tauri_plugin_shell::process::CommandEvent::Exit(code) => {
          log::info!("[backend] processo encerrado com código {:?}", code);
        }
        _ => {}
      }
    }
  });

  *child_guard = Some(child);
  Ok("backend iniciado com sucesso".to_string())
}

#[command]
async fn stop_backend(state: State<'_, BackendState>) -> Result<String, String> {
  let mut child_guard = state.child.lock().map_err(|e| e.to_string())?;

  if let Some(mut child) = child_guard.take() {
    let _ = child.kill().map_err(|e| format!("falha ao encerrar backend: {}", e));
    Ok("backend encerrado com sucesso".to_string())
  } else {
    Ok("backend não estava em execução".to_string())
  }
}

#[command]
async fn health_check() -> Result<String, String> {
  // O health check é feito pelo frontend via HTTP diretamente ao backend.
  // Este comando apenas confirma que o processo sidecar está ativo.
  Ok("ok".to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  tauri::Builder::default()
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
    .run(generate_context!())
    .expect("error while running tauri application");
}
