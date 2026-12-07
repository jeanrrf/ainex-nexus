// Extension: ainex-task-planner
// Canvas para planejamento de tarefas com drag-and-drop, dependências, status e prioridades

import { createServer } from "node:http";
import { joinSession, createCanvas } from "@microsoft/copilot-sdk/extension";
import manifest from "./extension.json" with { type: "json" };

// In-memory task store per canvas instance
const taskStores = new Map();
const servers = new Map();

function generateId() {
    return `task-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function getStore(instanceId) {
    if (!taskStores.has(instanceId)) {
        taskStores.set(instanceId, new Map());
    }
    return taskStores.get(instanceId);
}

function renderHtml(instanceId) {
    return `<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>AINEX Task Planner</title>
    <style>
      * { box-sizing: border-box; }
      body { font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 1rem; background: #0d1117; color: #e6edf3; }
      h1 { font-size: 1.25rem; margin: 0 0 1rem; color: #58a6ff; }
      .toolbar { display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap; }
      button { background: #21262d; border: 1px solid #30363d; color: #e6edf3; padding: 0.5rem 1rem; border-radius: 6px; cursor: pointer; font-size: 0.875rem; }
      button:hover { background: #30363d; border-color: #58a6ff; }
      button.primary { background: #238636; border-color: #238636; }
      button.primary:hover { background: #2ea043; }
      button.danger { background: #da3633; border-color: #da3633; }
      button.danger:hover { background: #f85149; }
      input, select, textarea { background: #161b22; border: 1px solid #30363d; color: #e6edf3; padding: 0.5rem; border-radius: 6px; font-size: 0.875rem; }
      input:focus, select:focus, textarea:focus { outline: none; border-color: #58a6ff; }
      .task-list { display: flex; flex-direction: column; gap: 0.5rem; }
      .task { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 1rem; display: grid; grid-template-columns: auto 1fr auto; gap: 1rem; align-items: start; transition: border-color 0.2s; }
      .task:hover { border-color: #484f58; }
      .task.dragging { opacity: 0.5; border-color: #58a6ff; }
      .task.drag-over { border-color: #2ea043; box-shadow: 0 0 0 2px #2ea04340; }
      .task-header { grid-column: 1 / -1; display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap; }
      .task-title { font-weight: 600; font-size: 0.9375rem; }
      .task-meta { display: flex; gap: 0.5rem; flex-wrap: wrap; font-size: 0.75rem; margin-top: 0.25rem; }
      .badge { padding: 0.125rem 0.5rem; border-radius: 9999px; font-weight: 500; }
      .badge-pending { background: #30363d; color: #8b949e; }
      .badge-in_progress { background: #1f6feb20; color: #58a6ff; border: 1px solid #1f6feb40; }
      .badge-done { background: #23863620; color: #3fb950; border: 1px solid #23863640; }
      .badge-blocked { background: #da363320; color: #f85149; border: 1px solid #da363340; }
      .badge-low { background: #30363d; color: #8b949e; }
      .badge-medium { background: #d2992220; color: #d29922; border: 1px solid #d2992240; }
      .badge-high { background: #bc4c0020; color: #f0883e; border: 1px solid #bc4c0040; }
      .badge-critical { background: #da363320; color: #f85149; border: 1px solid #da363340; }
      .task-desc { grid-column: 2; color: #8b949e; font-size: 0.8125rem; line-height: 1.5; margin-top: 0.5rem; }
      .task-deps { grid-column: 2; font-size: 0.75rem; color: #8b949e; margin-top: 0.5rem; }
      .task-actions { display: flex; gap: 0.25rem; flex-wrap: wrap; }
      .task-actions button { padding: 0.25rem 0.5rem; font-size: 0.75rem; }
      .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: center; justify-content: center; z-index: 100; }
      .modal.hidden { display: none; }
      .modal-content { background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 1.5rem; width: 100%; max-width: 500px; max-height: 90vh; overflow-y: auto; }
      .modal h2 { margin: 0 0 1rem; color: #58a6ff; }
      .form-group { margin-bottom: 1rem; }
      .form-group label { display: block; margin-bottom: 0.25rem; font-size: 0.8125rem; color: #8b949e; }
      .form-row { display: flex; gap: 1rem; }
      .form-row > * { flex: 1; }
      .modal-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 1.5rem; }
      .empty-state { text-align: center; padding: 3rem; color: #484f58; }
      .drag-handle { cursor: grab; color: #484f58; padding: 0.25rem; }
      .drag-handle:active { cursor: grabbing; }
      .dependency-tag { background: #21262d; border: 1px solid #30363d; padding: 0.125rem 0.375rem; border-radius: 4px; font-size: 0.6875rem; color: #8b949e; }
    </style>
  </head>
  <body>
    <div class="toolbar">
      <h1>AINEX Task Planner</h1>
      <button id="btn-new" class="primary">+ Nova Tarefa</button>
      <button id="btn-ready">Tarefas Prontas</button>
      <button id="btn-refresh">Atualizar</button>
    </div>
    <div id="task-list" class="task-list"></div>

    <div id="modal" class="modal hidden">
      <div class="modal-content">
        <h2 id="modal-title">Nova Tarefa</h2>
        <form id="task-form">
          <input type="hidden" id="task-id" />
          <div class="form-group">
            <label>Título *</label>
            <input type="text" id="task-title" required placeholder="Título da tarefa" />
          </div>
          <div class="form-group">
            <label>Descrição</label>
            <textarea id="task-desc" rows="3" placeholder="Descrição detalhada..."></textarea>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Status</label>
              <select id="task-status">
                <option value="pending">Pendente</option>
                <option value="in_progress">Em Progresso</option>
                <option value="done">Concluída</option>
                <option value="blocked">Bloqueada</option>
              </select>
            </div>
            <div class="form-group">
              <label>Prioridade</label>
              <select id="task-priority">
                <option value="low">Baixa</option>
                <option value="medium" selected>Média</option>
                <option value="high">Alta</option>
                <option value="critical">Crítica</option>
              </select>
            </div>
          </div>
          <div class="form-group">
            <label>Dependências (IDs de tarefas que devem ser concluídas antes)</label>
            <input type="text" id="task-deps" placeholder="task-1, task-2" />
            <div id="dep-suggestions" style="margin-top: 0.5rem; display: flex; flex-wrap: gap: 0.25rem;"></div>
          </div>
          <div class="modal-actions">
            <button type="button" id="btn-cancel">Cancelar</button>
            <button type="submit" class="primary">Salvar</button>
          </div>
        </form>
      </div>
    </div>

    <script>
      const instanceId = '${instanceId}';
      let tasks = [];
      let editingId = null;

      const $ = (sel) => document.querySelector(sel);
      const $$ = (sel) => document.querySelectorAll(sel);

      function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
      }

      function statusBadge(status) {
        const labels = { pending: 'Pendente', in_progress: 'Em Progresso', done: 'Concluída', blocked: 'Bloqueada' };
        return '<span class="badge badge-' + status + '">' + labels[status] + '</span>';
      }

      function priorityBadge(priority) {
        const labels = { low: 'Baixa', medium: 'Média', high: 'Alta', critical: 'Crítica' };
        return '<span class="badge badge-' + priority + '">' + labels[priority] + '</span>';
      }

      function renderTasks() {
        const list = $('#task-list');
        if (tasks.length === 0) {
          list.innerHTML = '<div class="empty-state">Nenhuma tarefa. Clique em "Nova Tarefa" para começar.</div>';
          return;
        }
        list.innerHTML = tasks.map(task => {
          const depsHtml = (task.depends_on || []).length > 0
            ? '<div class="task-deps">Dependências: ' + (task.depends_on || []).map(d => '<span class="dependency-tag">' + escapeHtml(d) + '</span>').join(' ') + '</div>'
            : '';
          return '<div class="task" draggable="true" data-id="' + escapeHtml(task.id) + '">' +
            '<div class="drag-handle" title="Arrastar para reordenar">⋮⋮</div>' +
            '<div class="task-header">' +
              '<span class="task-title">' + escapeHtml(task.title) + '</span>' +
              statusBadge(task.status) +
              priorityBadge(task.priority) +
            '</div>' +
            (task.description ? '<div class="task-desc">' + escapeHtml(task.description) + '</div>' : '') +
            depsHtml +
            '<div class="task-actions">' +
              '<button class="btn-edit" data-id="' + escapeHtml(task.id) + '">Editar</button>' +
              '<button class="btn-delete danger" data-id="' + escapeHtml(task.id) + '">Excluir</button>' +
            '</div>' +
          '</div>';
        }).join('');
        attachDragDrop();
      }

      function attachDragDrop() {
        let dragged = null;
        $$('.task').forEach(el => {
          el.addEventListener('dragstart', e => {
            dragged = el;
            el.classList.add('dragging');
            e.dataTransfer.effectAllowed = 'move';
          });
          el.addEventListener('dragend', e => {
            el.classList.remove('dragging');
            dragged = null;
            $$('.task').forEach(t => t.classList.remove('drag-over'));
          });
          el.addEventListener('dragover', e => {
            e.preventDefault();
            e.dataTransfer.dropEffect = 'move';
            if (dragged && dragged !== el) {
              $$('.task').forEach(t => t.classList.remove('drag-over'));
              el.classList.add('drag-over');
            }
          });
          el.addEventListener('drop', e => {
            e.preventDefault();
            if (dragged && dragged !== el) {
              const fromId = dragged.dataset.id;
              const toId = el.dataset.id;
              const fromIdx = tasks.findIndex(t => t.id === fromId);
              const toIdx = tasks.findIndex(t => t.id === toId);
              if (fromIdx !== -1 && toIdx !== -1) {
                const [removed] = tasks.splice(fromIdx, 1);
                tasks.splice(toIdx, 0, removed);
                saveAndRender();
                notifyReorder();
              }
            }
            $$('.task').forEach(t => t.classList.remove('drag-over'));
          });
        });
      }

      function saveAndRender() {
        renderTasks();
        fetch('/api/tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'save_all', tasks })
        }).catch(() => {});
      }

      function notifyReorder() {
        fetch('/api/tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'reorder', task_ids: tasks.map(t => t.id) })
        }).catch(() => {});
      }

      function openModal(task = null) {
        editingId = task?.id || null;
        $('#modal-title').textContent = task ? 'Editar Tarefa' : 'Nova Tarefa';
        $('#task-id').value = task?.id || '';
        $('#task-title').value = task?.title || '';
        $('#task-desc').value = task?.description || '';
        $('#task-status').value = task?.status || 'pending';
        $('#task-priority').value = task?.priority || 'medium';
        $('#task-deps').value = (task?.depends_on || []).join(', ');
        updateDepSuggestions();
        $('#modal').classList.remove('hidden');
        $('#task-title').focus();
      }

      function closeModal() {
        $('#modal').classList.add('hidden');
        editingId = null;
      }

      function updateDepSuggestions() {
        const container = $('#dep-suggestions');
        const available = tasks.filter(t => t.id !== editingId && t.status === 'done');
        if (available.length === 0) {
          container.innerHTML = '<span style="font-size:0.75rem;color:#8b949e;">Nenhuma tarefa concluída disponível</span>';
          return;
        }
        container.innerHTML = available.map(t =>
          '<button type="button" class="dep-suggestion" data-id="' + escapeHtml(t.id) + '" style="padding:0.125rem 0.5rem;font-size:0.7rem;background:#21262d;border:1px solid #30363d;border-radius:4px;cursor:pointer;">' + escapeHtml(t.title) + '</button>'
        ).join(' ');
        $$('.dep-suggestion').forEach(btn => {
          btn.addEventListener('click', () => {
            const current = $('#task-deps').value.split(',').map(s => s.trim()).filter(Boolean);
            if (!current.includes(btn.dataset.id)) {
              current.push(btn.dataset.id);
              $('#task-deps').value = current.join(', ');
            }
          });
        });
      }

      $('#btn-new').addEventListener('click', () => openModal());
      $('#btn-cancel').addEventListener('click', closeModal);
      $('#modal').addEventListener('click', e => { if (e.target === e.currentTarget) closeModal(); });

      $('#task-form').addEventListener('submit', async e => {
        e.preventDefault();
        const id = $('#task-id').value || generateId();
        const deps = $('#task-deps').value.split(',').map(s => s.trim()).filter(Boolean);
        const task = {
          id,
          title: $('#task-title').value,
          description: $('#task-desc').value,
          status: $('#task-status').value,
          priority: $('#task-priority').value,
          depends_on: deps,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString()
        };
        if (editingId) {
          const idx = tasks.findIndex(t => t.id === editingId);
          if (idx !== -1) tasks[idx] = { ...tasks[idx], ...task, updated_at: new Date().toISOString() };
        } else {
          tasks.unshift(task);
        }
        closeModal();
        saveAndRender();
      });

      $('#task-list').addEventListener('click', async e => {
        const editBtn = e.target.closest('.btn-edit');
        const delBtn = e.target.closest('.btn-delete');
        if (editBtn) {
          const task = tasks.find(t => t.id === editBtn.dataset.id);
          if (task) openModal(task);
        }
        if (delBtn) {
          if (confirm('Excluir esta tarefa?')) {
            tasks = tasks.filter(t => t.id !== delBtn.dataset.id);
            saveAndRender();
          }
        }
      });

      $('#btn-ready').addEventListener('click', async () => {
        const res = await fetch('/api/tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'get_ready' })
        });
        const data = await res.json();
        if (data.tasks && data.tasks.length > 0) {
          alert('Tarefas prontas para iniciar:\\n' + data.tasks.map(t => '- ' + t.title + ' (' + t.id + ')').join('\\n'));
        } else {
          alert('Nenhuma tarefa pronta (todas têm dependências pendentes ou já concluídas).');
        }
      });

      $('#btn-refresh').addEventListener('click', loadTasks);

      async function loadTasks() {
        try {
          const res = await fetch('/api/tasks');
          const data = await res.json();
          if (data.tasks) {
            tasks = data.tasks;
            renderTasks();
          }
        } catch (err) {
          console.error('Erro ao carregar tarefas:', err);
        }
      }

      function generateId() {
        return 'task-' + Date.now() + '-' + Math.random().toString(36).slice(2, 7);
      }

      loadTasks();
    </script>
  </body>
</html>`;
}

async function startServer(instanceId) {
    const store = getStore(instanceId);
    const server = createServer(async (req, res) => {
        res.setHeader("Access-Control-Allow-Origin", "*");
        res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
        res.setHeader("Access-Control-Allow-Headers", "Content-Type");

        if (req.method === "OPTIONS") {
            res.writeHead(204);
            res.end();
            return;
        }

        const url = new URL(req.url, `http://localhost`);
        
        if (url.pathname === "/api/tasks") {
            if (req.method === "GET") {
                const tasks = Array.from(store.values()).sort((a, b) => 
                    new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
                );
                res.setHeader("Content-Type", "application/json");
                res.end(JSON.stringify({ tasks }));
                return;
            }
            if (req.method === "POST") {
                let body = "";
                req.on("data", chunk => body += chunk);
                req.on("end", () => {
                    try {
                        const data = JSON.parse(body || "{}");
                        let response = { ok: true };
                        
                        switch (data.action) {
                            case "save_all":
                                store.clear();
                                for (const task of data.tasks) {
                                    store.set(task.id, task);
                                }
                                break;
                            case "reorder":
                                // Reorder is handled client-side, just acknowledge
                                break;
                            case "get_ready":
                                const allTasks = Array.from(store.values());
                                const doneIds = new Set(allTasks.filter(t => t.status === "done").map(t => t.id));
                                const ready = allTasks.filter(t => 
                                    t.status !== "done" && 
                                    (t.depends_on || []).every(dep => doneIds.has(dep))
                                );
                                response = { tasks: ready };
                                break;
                        }
                        res.setHeader("Content-Type", "application/json");
                        res.end(JSON.stringify(response));
                    } catch (e) {
                        res.writeHead(400);
                        res.end(JSON.stringify({ error: e.message }));
                    }
                });
                return;
            }
        }

        // Serve HTML for all other routes
        res.setHeader("Content-Type", "text/html; charset=utf-8");
        res.end(renderHtml(instanceId));
    });
    await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    const port = typeof address === "object" && address ? address.port : 0;
    return { server, url: `http://127.0.0.1:${port}/` };
}

// Action handlers for agent-called actions
// The SDK passes a single argument which may be the input directly or an object with {ctx, input}
function extractInput(args) {
    console.log(`[DEBUG] extractInput called with args count:`, args.length);
    console.log(`[DEBUG] extractInput arg[0]:`, JSON.stringify(args[0], null, 2));
    if (args[1]) console.log(`[DEBUG] extractInput arg[1]:`, JSON.stringify(args[1], null, 2));
    
    // If first arg has instanceId, it's ctx; second arg is input
    // If first arg has title/id/etc, it's input directly
    if (args.length === 1) {
        const arg = args[0];
        if (arg && typeof arg === 'object' && 'instanceId' in arg) {
            return { ctx: arg, input: {} };
        }
        // Check if it looks like an input object (has title, id, etc.)
        if (arg && typeof arg === 'object' && ('title' in arg || 'id' in arg || 'task_ids' in arg)) {
            return { ctx: { instanceId: 'unknown' }, input: arg };
        }
        return { ctx: { instanceId: 'unknown' }, input: arg || {} };
    }
    // If two args, first is ctx, second is input
    if (args.length >= 2) {
        return { ctx: args[0], input: args[1] || {} };
    }
    return { ctx: { instanceId: 'unknown' }, input: {} };
}

const actionHandlers = {
    get_tasks: async (...args) => {
        const { ctx, input } = extractInput(args);
        const store = getStore(ctx.instanceId);
        const tasks = Array.from(store.values()).sort((a, b) => 
            new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
        );
        return { tasks };
    },
    create_task: async (...args) => {
        const { ctx, input } = extractInput(args);
        const store = getStore(ctx.instanceId);
        const id = `task-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        const task = {
            id,
            title: input.title,
            description: input.description || "",
            status: input.status || "pending",
            priority: input.priority || "medium",
            depends_on: input.depends_on || [],
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString()
        };
        store.set(id, task);
        return { task };
    },
    update_task: async (...args) => {
        const { ctx, input } = extractInput(args);
        console.log(`[DEBUG] update_task extracted input:`, JSON.stringify(input, null, 2));
        const store = getStore(ctx.instanceId);
        const { id, ...updates } = input;
        console.log(`[DEBUG] update_task id:`, id);
        const existing = store.get(id);
        if (!existing) {
            throw new Error(`Task ${id} not found`);
        }
        const updated = { ...existing, ...updates, updated_at: new Date().toISOString() };
        store.set(id, updated);
        return { task: updated };
    },
    delete_task: async (...args) => {
        const { ctx, input } = extractInput(args);
        const store = getStore(ctx.instanceId);
        const deleted = store.delete(input.id);
        return { ok: deleted };
    },
    reorder_tasks: async (...args) => {
        const { ctx, input } = extractInput(args);
        // Reorder is primarily client-side; this acknowledges the action
        return { ok: true, task_ids: input.task_ids };
    },
    get_ready_tasks: async (...args) => {
        const { ctx, input } = extractInput(args);
        const store = getStore(ctx.instanceId);
        const allTasks = Array.from(store.values());
        const doneIds = new Set(allTasks.filter(t => t.status === "done").map(t => t.id));
        const ready = allTasks.filter(t => 
            t.status !== "done" && 
            (t.depends_on || []).every(dep => doneIds.has(dep))
        );
        return { tasks: ready };
    },
};

const [declaration] = manifest.canvases;

const session = await joinSession({
    canvases: { definitions: [
        createCanvas({
            ...declaration,
            actions: declaration.actions?.map((action) => {
                const handler = Object.hasOwn(actionHandlers, action.name)
                    ? actionHandlers[action.name]
                    : undefined;
                if (typeof handler !== "function") {
                    throw new Error(`No handler for action "${action.name}" declared in extension.json`);
                }
                return { ...action, handler };
            }),
            open: async (ctx) => {
                let entry = servers.get(ctx.instanceId);
                if (!entry) {
                    entry = await startServer(ctx.instanceId);
                    servers.set(ctx.instanceId, entry);
                }
                return {
                    title: declaration.displayName,
                    url: entry.url,
                };
            },
            onClose: async (ctx) => {
                const entry = servers.get(ctx.instanceId);
                if (entry) {
                    servers.delete(ctx.instanceId);
                    await new Promise((resolve) => entry.server.close(() => resolve()));
                }
                taskStores.delete(ctx.instanceId);
            },
        }),
    ] },
});
