import json
import os
import threading
import urllib.request
import urllib.error
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path

APP_NAME = "Ghost"
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "Ghost"
APP_DIR.mkdir(parents=True, exist_ok=True)
DATA_PATH = APP_DIR / "chats.json"
SETTINGS_PATH = APP_DIR / "settings.json"

DEFAULT_SETTINGS = {
    "base_url": "https://beta.token-router.org/v1",
    "api_key": "",
    "models": [],
    "model": ""
}

def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

class GhostApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Ghost")
        self.root.geometry("1100x720")
        self.root.minsize(820, 560)
        try:
            self.root.iconbitmap(self.resource("assets/ghost.ico"))
        except Exception:
            pass

        self.settings = read_json(SETTINGS_PATH, DEFAULT_SETTINGS.copy())
        self.settings.setdefault("providers", {
            "Token Router": {"base_url": "https://beta.token-router.org/v1", "api_key": "", "model": ""}
        })
        self.settings.setdefault("active_provider", "Token Router")
        self.settings.setdefault("theme", "Тёмная")
        self.settings.setdefault("font_size", 11)
        self.settings.setdefault("fallback_enabled", True)
        self.settings.setdefault("fallback_models", [])
        self.chats = read_json(DATA_PATH, [])
        self.current_id = None
        self.busy = False
        self.photo = None
        self.build()
        if not self.chats:
            self.create_chat()
        else:
            self.current_id = self.chats[0]["id"]
            self.refresh_sidebar()
            self.render_chat()
        self.set_status("Добро пожаловать в Ghost! Добавь API-ключ в настройках, чтобы начать.")

    def resource(self, relative):
        import sys
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        return str(root / relative)

    def save(self):
        DATA_PATH.write_text(json.dumps(self.chats, ensure_ascii=False, indent=2), encoding="utf-8")
        # Save API settings locally in the current Windows user profile.
        SETTINGS_PATH.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")

    def build(self):
        self.root.configure(bg="#0b0c12")
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TCombobox", fieldbackground="#202331", background="#202331",
                        foreground="#f4f4f8", arrowcolor="#ffffff")

        shell = tk.Frame(self.root, bg="#0b0c12")
        shell.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(shell, bg="#11131d", width=250)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg="#11131d")
        brand.pack(fill="x", padx=18, pady=(22, 18))
        tk.Label(brand, text="👻", bg="#11131d", fg="white",
                 font=("Segoe UI Emoji", 23)).pack(side="left")
        tk.Label(brand, text="GHOST", bg="#11131d", fg="#f7f7fb",
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=10)

        self.make_button(self.sidebar, "+   Новый чат", self.create_chat,
                         fill="#282b3c").pack(fill="x", padx=14, pady=(0, 6))
        actions = tk.Frame(self.sidebar, bg="#11131d")
        actions.pack(fill="x", padx=12, pady=(0, 12))
        self.make_button(actions, "Переименовать", self.rename_chat, "#202331").pack(side="left", expand=True, fill="x", padx=(0, 3))
        self.make_button(actions, "Удалить", self.delete_chat, "#422a35").pack(side="left", expand=True, fill="x", padx=(3, 0))
        tk.Label(self.sidebar, text="ИСТОРИЯ", bg="#11131d", fg="#777f99",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=18, pady=(4, 8))
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(self.sidebar, textvariable=self.search_var,
                                     bg="#202331", fg="#dfe2ee", insertbackground="white",
                                     relief="flat", font=("Segoe UI", 9))
        self.search_entry.pack(fill="x", padx=12, pady=(0, 7), ipady=7)
        self.search_entry.insert(0, "Поиск по чатам…")
        self.search_entry.bind("<FocusIn>", self.clear_search_placeholder)
        self.search_var.trace_add("write", lambda *_: self.refresh_sidebar())

        self.chat_list = tk.Listbox(self.sidebar, bg="#11131d", fg="#dfe2ee",
                                    selectbackground="#383451", selectforeground="white",
                                    relief="flat", borderwidth=0, activestyle="none",
                                    font=("Segoe UI", 10), highlightthickness=0)
        self.chat_list.pack(fill="both", expand=True, padx=10)
        self.chat_list.bind("<<ListboxSelect>>", self.select_chat)

        self.make_button(self.sidebar, "⚙   Настройки подключения", self.open_settings,
                         fill="#202331").pack(fill="x", padx=14, pady=14)

        main = tk.Frame(shell, bg="#0b0c12")
        main.pack(side="left", fill="both", expand=True)

        top = tk.Frame(main, bg="#0b0c12")
        top.pack(fill="x", padx=28, pady=(20, 10))
        self.chat_title = tk.Label(top, text="Новый чат", bg="#0b0c12", fg="#f5f5fa",
                                   font=("Segoe UI", 14, "bold"))
        self.chat_title.pack(side="left")
        self.model_badge = tk.Label(top, text="Модель не выбрана", bg="#1a1c29",
                                    fg="#b9b4e8", font=("Segoe UI", 9), padx=12, pady=6)
        self.model_badge.pack(side="right", padx=(8, 0))
        self.chat_model_var = tk.StringVar()
        self.chat_model_entry = tk.Entry(top, textvariable=self.chat_model_var, width=25,
                                         bg="#202331", fg="#dfe2ee", insertbackground="white",
                                         relief="flat", font=("Segoe UI", 9))
        self.chat_model_entry.pack(side="right", padx=6, ipady=5)
        self.chat_model_entry.insert(0, "Модель для этого чата")
        self.chat_model_entry.bind("<FocusIn>", self.clear_chat_model_placeholder)
        self.make_button(top, "Применить", self.save_chat_model, "#34384c").pack(side="right")

        self.body = tk.Frame(main, bg="#0b0c12")
        self.body.pack(fill="both", expand=True, padx=28, pady=8)

        self.transcript = tk.Text(self.body, wrap="word", bg="#11131d", fg="#e9eaf2",
                                  insertbackground="white", relief="flat", bd=0,
                                  padx=22, pady=18, font=("Segoe UI", 11),
                                  spacing1=5, spacing3=8)
        self.transcript.pack(fill="both", expand=True)
        self.transcript.tag_configure("user", foreground="#b7aaff", font=("Segoe UI", 10, "bold"))
        self.transcript.tag_configure("assistant", foreground="#f0f1f7", font=("Segoe UI", 10))
        self.transcript.tag_configure("muted", foreground="#8990a7", font=("Segoe UI", 9))
        self.apply_appearance()

        composer = tk.Frame(main, bg="#0b0c12")
        composer.pack(fill="x", padx=28, pady=(8, 10))
        self.input = tk.Text(composer, height=3, wrap="word", bg="#1a1d2a", fg="#f6f6fb",
                             insertbackground="white", relief="flat", bd=0,
                             padx=14, pady=12, font=("Segoe UI", 11))
        self.input.pack(side="left", fill="both", expand=True)
        self.input.bind("<Control-Return>", lambda e: self.send())
        self.send_btn = self.make_button(composer, "Отправить  ↑", self.send, fill="#7564d8")
        self.send_btn.pack(side="left", padx=(10, 0), fill="y")

        self.status = tk.Label(main, text="", bg="#0b0c12", fg="#8990a7",
                               anchor="w", font=("Segoe UI", 9))
        self.status.pack(fill="x", padx=30, pady=(0, 12))

    def clear_search_placeholder(self, _event=None):
        if self.search_entry.get() == "Поиск по чатам…":
            self.search_entry.delete(0, "end")

    def make_button(self, parent, text, command, fill):
        return tk.Button(parent, text=text, command=command, bg=fill, fg="white",
                         activebackground="#45405f", activeforeground="white",
                         relief="flat", bd=0, cursor="hand2", padx=14, pady=11,
                         font=("Segoe UI", 9, "bold"))

    def current_chat(self):
        return next((c for c in self.chats if c["id"] == self.current_id), None)

    def create_chat(self):
        import uuid
        chat = {"id": uuid.uuid4().hex, "title": "Новый чат", "messages": []}
        self.chats.insert(0, chat)
        self.current_id = chat["id"]
        self.save()
        self.refresh_sidebar()
        self.render_chat()

    def rename_chat(self):
        chat = self.current_chat()
        if not chat:
            return
        title = simpledialog.askstring("Переименовать чат", "Новое название:",
                                       initialvalue=chat.get("title", "Новый чат"), parent=self.root)
        if title and title.strip():
            chat["title"] = title.strip()[:80]
            self.save()
            self.refresh_sidebar()
            self.render_chat()

    def delete_chat(self):
        chat = self.current_chat()
        if not chat:
            return
        if not messagebox.askyesno("Удалить чат", f"Удалить чат «{chat.get('title', 'Новый чат')}»?", parent=self.root):
            return
        self.chats = [c for c in self.chats if c["id"] != self.current_id]
        self.current_id = self.chats[0]["id"] if self.chats else None
        self.save()
        if self.current_id is None:
            self.create_chat()
        else:
            self.refresh_sidebar()
            self.render_chat()

    def refresh_sidebar(self):
        self.chat_list.delete(0, "end")
        query = ""
        try:
            query = self.search_var.get().strip().lower()
            if query == "поиск по чатам…":
                query = ""
        except Exception:
            pass
        self.visible_chats = [c for c in self.chats
                              if query in c.get("title", "").lower()]
        for chat in self.visible_chats:
            self.chat_list.insert("end", chat.get("title", "Новый чат"))
        for i, chat in enumerate(self.visible_chats):
            if chat["id"] == self.current_id:
                self.chat_list.selection_set(i)
                self.chat_list.activate(i)
                break

    def select_chat(self, _event=None):
        selection = self.chat_list.curselection()
        if selection:
            self.current_id = self.visible_chats[selection[0]]["id"]
            self.render_chat()

    def render_chat(self):
        chat = self.current_chat()
        if not chat:
            return
        self.chat_title.config(text=chat.get("title", "Новый чат"))
        if hasattr(self, "chat_model_var"):
            self.chat_model_var.set(chat.get("model", "") or "Модель для этого чата")
        self.model_badge.config(text=chat.get("model") or self.active_config().get("model") or "Автовыбор")
        self.transcript.config(state="normal")
        self.transcript.delete("1.0", "end")
        if not chat["messages"]:
            self.show_welcome()
        else:
            for msg in chat["messages"]:
                role = msg.get("role")
                self.transcript.insert("end", ("ТЫ\n" if role == "user" else "МОЙ AI\n"),
                                       "user" if role == "user" else "muted")
                self.transcript.insert("end", msg.get("content", "") + "\n\n",
                                       "user" if role == "user" else "assistant")
        self.transcript.config(state="disabled")
        self.transcript.see("end")

    def show_welcome(self):
        try:
            self.photo = tk.PhotoImage(file=self.resource("assets/ghost.png"))
            # Downsample the square artwork for a light, compact welcome view.
            factor = max(1, self.photo.width() // 190)
            if factor > 1:
                self.photo = self.photo.subsample(factor, factor)
            self.transcript.image_create("end", image=self.photo)
            self.transcript.insert("end", "\n\n", "assistant")
        except Exception:
            self.transcript.insert("end", "👻\n\n", "assistant")
        self.transcript.insert("end", "Привет! Я Ghost — твой AI-помощник.\n", "assistant")
        self.transcript.insert("end", "Напиши, что будем делать сегодня.", "muted")

    def clear_chat_model_placeholder(self, _event=None):
        if self.chat_model_entry.get() == "Модель для этого чата":
            self.chat_model_entry.delete(0, "end")

    def save_chat_model(self):
        chat = self.current_chat()
        if not chat:
            return
        value = self.chat_model_entry.get().strip()
        chat["model"] = "" if value == "Модель для этого чата" else value
        self.save()
        self.set_status("Модель этого чата сохранена." if chat["model"] else "Для чата используются модели из настроек.")

    def set_status(self, text):
        self.status.config(text=text)

    def apply_appearance(self):
        themes = {
            "Тёмная": ("#0b0c12", "#11131d", "#e9eaf2"),
            "Полуночная": ("#101827", "#172235", "#eef5ff"),
            "Светлая": ("#edf0f7", "#ffffff", "#202638")
        }
        bg, panel, fg = themes.get(self.settings.get("theme", "Тёмная"), themes["Тёмная"])
        try:
            self.root.configure(bg=bg)
            self.transcript.configure(bg=panel, fg=fg,
                                      font=("Segoe UI", int(self.settings.get("font_size", 11))))
            self.status.configure(bg=bg)
            self.chat_title.configure(bg=bg, fg=fg)
            self.model_badge.configure(bg=panel)
            self.body.configure(bg=bg)
            self.sidebar.configure(bg=panel)
        except Exception:
            pass

    def active_config(self):
        provider = self.settings.get("active_provider", "Token Router")
        return self.settings.setdefault("providers", {}).setdefault(
            provider, {"base_url": "https://beta.token-router.org/v1", "api_key": "", "model": ""})

    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("Настройки Ghost")
        win.geometry("650x720")
        win.configure(bg="#151824")
        win.transient(self.root)
        win.grab_set()

        # Migrate the first prototype's single-provider settings.
        if "providers" not in self.settings:
            self.settings["providers"] = {
                "Token Router": {
                    "base_url": self.settings.get("base_url", "https://beta.token-router.org/v1"),
                    "api_key": self.settings.get("api_key", ""),
                    "model": self.settings.get("model", "")
                }
            }
        self.settings.setdefault("active_provider", "Token Router")
        self.settings.setdefault("theme", "Тёмная")

        tk.Label(win, text="Настройки Ghost", bg="#151824", fg="white",
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=22, pady=(18, 5))
        tk.Label(win, text="Подключения, модели и внешний вид",
                 bg="#151824", fg="#aeb4c8", font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=(0, 10))

        providers = self.settings["providers"]
        provider_var = tk.StringVar(value=self.settings.get("active_provider", "Token Router"))
        tk.Label(win, text="Провайдер", bg="#151824", fg="#c5c8d6").pack(anchor="w", padx=22)
        provider_combo = ttk.Combobox(win, textvariable=provider_var,
                                      values=list(providers.keys()), state="readonly")
        provider_combo.pack(fill="x", padx=22, pady=(4, 8), ipady=4)

        def field(label, value="", secret=False):
            tk.Label(win, text=label, bg="#151824", fg="#c5c8d6",
                     font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=(7, 3))
            ent = tk.Entry(win, bg="#24293a", fg="white", insertbackground="white",
                           relief="flat", font=("Segoe UI", 10), show="•" if secret else "")
            ent.pack(fill="x", padx=22, ipady=7)
            ent.insert(0, value)
            return ent

        current = providers.get(provider_var.get(), {})
        base_entry = field("API Base URL", current.get("base_url", ""))
        key_entry = field("API-ключ", current.get("api_key", ""), True)
        model_entry = field("ID модели (необязательно)", current.get("model", ""))

        def test_connection():
            providers[provider_var.get()] = {
                "base_url": base_entry.get().strip().rstrip("/"),
                "api_key": key_entry.get().strip(),
                "model": model_entry.get().strip()
            }
            try:
                result = self.api_call("/models", provider_name=provider_var.get())
                ids = [item.get("id", "") for item in result.get("data", []) if item.get("id")]
                messagebox.showinfo("Подключение работает", "API доступен. Найдено моделей: " + str(len(ids)) +
                                    ("\n\n" + "\n".join(ids[:20]) if ids else "\nСписок моделей пуст."), parent=win)
            except Exception as exc:
                messagebox.showerror("Ошибка подключения", str(exc), parent=win)

        self.make_button(win, "Проверить API и список моделей", test_connection, "#34384c").pack(
            anchor="w", padx=22, pady=8)

        def load_provider(_event=None):
            cfg = providers.get(provider_var.get(), {})
            for entry, value in ((base_entry, cfg.get("base_url", "")),
                                 (key_entry, cfg.get("api_key", "")),
                                 (model_entry, cfg.get("model", ""))):
                entry.delete(0, "end")
                entry.insert(0, value)
        provider_combo.bind("<<ComboboxSelected>>", load_provider)

        def add_provider():
            name = simpledialog.askstring("Новый провайдер",
                                          "Название сервиса (например, DeepSeek):", parent=win)
            if not name or not name.strip():
                return
            name = name.strip()
            presets = {
                "openrouter": "https://openrouter.ai/api/v1",
                "groq": "https://api.groq.com/openai/v1",
                "deepseek": "https://api.deepseek.com",
                "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
                "token router": "https://beta.token-router.org/v1",
                "tokenrouter": "https://api.tokenrouter.com/v1"
            }
            preset_url = next((url for key_name, url in presets.items() if key_name in name.lower()), "")
            providers.setdefault(name, {"base_url": preset_url, "api_key": "", "model": ""})
            provider_combo.configure(values=list(providers.keys()))
            provider_var.set(name)
            load_provider()

        fallback_entry = field("Резервные бесплатные ID моделей (через запятую; только проверенные бесплатные)", 
                               ", ".join(self.settings.get("fallback_models", [])))
        tk.Label(win, text="Резервные модели используются только если основной запрос ограничен или недоступен.",
                 bg="#151824", fg="#aeb4c8", font=("Segoe UI", 8)).pack(anchor="w", padx=22, pady=(5, 3))

        def save_settings():
            providers[provider_var.get()] = {
                "base_url": base_entry.get().strip().rstrip("/"),
                "api_key": key_entry.get().strip(),
                "model": model_entry.get().strip()
            }
            self.settings["active_provider"] = provider_var.get()
            theme_var = theme_combo.get()
            self.settings["theme"] = theme_var
            self.settings["fallback_models"] = [x.strip() for x in fallback_entry.get().split(",") if x.strip()]
            self.settings["font_size"] = int(font_combo.get())
            self.save()
            self.apply_appearance()
            win.destroy()
            self.model_badge.config(text=self.active_config().get("model") or "Автовыбор")
            self.set_status("Настройки сохранены. Активный провайдер: " + provider_var.get())

        self.make_button(win, "+ Добавить провайдера", add_provider, "#34384c").pack(
            anchor="w", padx=22, pady=10)
        tk.Label(win, text="Подсказка: назови профиль Groq, DeepSeek, OpenRouter, Gemini или Token Router — адрес API подставится автоматически.",
                 bg="#151824", fg="#aeb4c8", font=("Segoe UI", 8), wraplength=590, justify="left").pack(
                     anchor="w", padx=22, pady=(0, 4))

        tk.Label(win, text="Тема оформления", bg="#151824", fg="#c5c8d6").pack(
            anchor="w", padx=22, pady=(8, 3))
        theme_combo = ttk.Combobox(win, values=["Тёмная", "Полуночная", "Светлая"],
                                   state="readonly")
        theme_combo.set(self.settings.get("theme", "Тёмная"))
        theme_combo.pack(fill="x", padx=22, ipady=4)
        tk.Label(win, text="Размер текста", bg="#151824", fg="#c5c8d6").pack(
            anchor="w", padx=22, pady=(8, 3))
        font_combo = ttk.Combobox(win, values=["9", "10", "11", "12", "13", "14", "15"],
                                  state="readonly")
        font_combo.set(str(self.settings.get("font_size", 11)))
        font_combo.pack(fill="x", padx=22, ipady=4)

        tk.Label(win, text="Ключи вводи только здесь. Не отправляй их сообщением в чат.",
                 bg="#151824", fg="#e4bd7b", font=("Segoe UI", 9)).pack(
                     anchor="w", padx=22, pady=10)
        self.make_button(win, "Сохранить настройки", save_settings, "#7564d8").pack(
            anchor="e", padx=22, pady=12)

    def send(self):
        if self.busy:
            return
        prompt = self.input.get("1.0", "end").strip()
        if not prompt:
            return
        self.input.delete("1.0", "end")
        chat = self.current_chat()
        chat["messages"].append({"role": "user", "content": prompt})
        if chat["title"] == "Новый чат":
            chat["title"] = prompt.replace("\n", " ")[:30]
        self.save()
        self.refresh_sidebar()
        self.render_chat()
        configured = any(cfg.get("api_key") and cfg.get("base_url")
                         for cfg in self.settings.get("providers", {}).values())
        if not configured:
            self.set_status("Добавь API-ключ хотя бы одного провайдера.")
            messagebox.showinfo("Нужен API-ключ", "Открой «Настройки подключения» и добавь ключ.")
            return
        self.busy = True
        self.send_btn.config(state="disabled", text="Думаю…")
        self.set_status("Отправляю запрос…")
        threading.Thread(target=self.request_answer, args=(chat["id"],), daemon=True).start()

    def api_call(self, path, body=None, provider_name=None):
        cfg = (self.settings.get("providers", {}).get(provider_name)
               if provider_name else self.active_config()) or {}
        base = cfg.get("base_url", "").rstrip("/")
        key = cfg.get("api_key", "")
        if not base or not key:
            raise RuntimeError("Не заполнены API Base URL или ключ.")
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(base + path, data=data, method="GET" if body is None else "POST")
        req.add_header("Authorization", "Bearer " + key)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"API вернул {err.code}: {detail[:800]}")

    def request_answer(self, chat_id):
        try:
            chat = next(c for c in self.chats if c["id"] == chat_id)
            providers = self.settings.get("providers", {})
            active_name = self.settings.get("active_provider", "Token Router")
            ordered_names = [active_name] + [n for n in providers if n != active_name]
            candidates = []
            chat_model = chat.get("model", "").strip()
            if chat_model:
                candidates.append((active_name, chat_model))
            for provider_name in ordered_names:
                cfg = providers.get(provider_name, {})
                if cfg.get("api_key") and cfg.get("base_url") and cfg.get("model"):
                    pair = (provider_name, cfg["model"].strip())
                    if pair not in candidates:
                        candidates.append(pair)
            # Fallback model IDs are explicit allowlist entries. They are tried only
            # through the active provider; Ghost never picks a random paid catalog model.
            active_cfg = providers.get(active_name, {})
            if active_cfg.get("api_key") and active_cfg.get("base_url"):
                for model_id in self.settings.get("fallback_models", []):
                    pair = (active_name, model_id.strip())
                    if model_id.strip() and pair not in candidates:
                        candidates.append(pair)
            if not candidates:
                raise RuntimeError(
                    "Добавь API-ключ и точный ID модели в настройках провайдера. "
                    "Ghost не выбирает случайную модель из каталога, чтобы избежать платных запросов."
                )
            messages = [{"role": "system", "content":
                         "Ты дружелюбный русскоязычный помощник. Пока не утверждай, что можешь "
                         "управлять компьютером или выполнять локальные действия."}]
            messages += [{"role": m["role"], "content": m["content"]}
                         for m in chat["messages"] if m["role"] in ("user", "assistant")]
            errors = []
            for provider_name, model in candidates:
                try:
                    result = self.api_call("/chat/completions",
                                           {"model": model, "messages": messages, "temperature": 0.6},
                                           provider_name=provider_name)
                    answer = result["choices"][0]["message"].get("content", "")
                    self.root.after(0, lambda a=answer, m=model, pn=provider_name:
                                    self.finish(chat_id, a, f"{pn} · {m}"))
                    return
                except Exception as err:
                    message = str(err)
                    errors.append(f"{provider_name} / {model}: {message}")
                    # Do not retry other providers for bad credentials, invalid model IDs,
                    # or billing/payment errors; these are configuration/account issues.
                    if any(code in message for code in ("API вернул 400", "API вернул 401", "API вернул 402", "API вернул 403")):
                        break
                    continue
            raise RuntimeError("Все настроенные бесплатные модели недоступны:\n" + "\n".join(errors))
        except Exception as exc:
            self.root.after(0, lambda: self.fail(str(exc)))

    def finish(self, chat_id, answer, model):
        chat = next(c for c in self.chats if c["id"] == chat_id)
        chat["messages"].append({"role": "assistant", "content": answer or "(Пустой ответ)"})
        self.save()
        if self.current_id == chat_id:
            self.render_chat()
        self.model_badge.config(text=model)
        self.set_status("Готово · " + model)
        self.busy = False
        self.send_btn.config(state="normal", text="Отправить  ↑")

    def fail(self, error):
        self.busy = False
        self.send_btn.config(state="normal", text="Отправить  ↑")
        self.set_status("Не удалось получить ответ.")
        messagebox.showerror("Ошибка подключения", error)

if __name__ == "__main__":
    root = tk.Tk()
    GhostApp(root)
    root.mainloop()
