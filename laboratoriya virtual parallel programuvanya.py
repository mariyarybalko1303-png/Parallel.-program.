import queue
import random
import threading
import time
import tkinter as tk
from tkinter import ttk


class SpinLock:
    """
    Кастомна реалізація Spinlock (активне очікування / busy waiting).
    Призначена для дидактичної демонстрації роботи спінлока у навчальному симуляторі.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._locked = False

    def acquire(self):
        # Активне очікування (busy waiting)
        while True:
            with self._lock:
                if not self._locked:
                    self._locked = True
                    return True
            time.sleep(0.001)  # Мікропауза для запобігання 100% завантаженню CPU в інтерфейсному симуляторі

    def release(self):
        with self._lock:
            self._locked = False

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


class NestableLocks:
    """
    Модель множинних / вкладених замків (Nestable / Multi-Locking).
    Симулює послідовне захоплення кількох залежних ресурсів (наприклад, Замок A та Замок B)
    у рамках одного потоку виконання.
    """

    def __init__(self, count: int = 2):
        self.locks = [threading.Lock() for _ in range(count)]

    def acquire(self):
        for lock in self.locks:
            lock.acquire()

    def release(self):
        for lock in reversed(self.locks):
            lock.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


class DynamicQueueSimulationApp:
    """
    Лабораторний симулятор паралельного програмування:
    1. Повноекранний режим із повністю адаптивним фоном.
    2. Покращений інтерфейс для списку замків (без синього виділення, з чітким шрифтом).
    3. Автоматичне налаштування бар'єра, замків та UI під кількість потоків.
    4. Підтримка Mutex, Spinlock, простих замків, вкладених замків та рекурсивних замків.
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Віртуальна лабораторія з паралельного програмування для початківців")

        # --- РОЗТЯГУВАННЯ НА ВЕСЬ ЕКРАН ТА ФОН ---
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.attributes("-fullscreen", True)

        self.root.minsize(1024, 700)

        # Колір фону головного вікна
        self.bg_color = "#f0f2f5"
        self.root.configure(bg=self.bg_color)

        # Налаштування стилів
        self.style = ttk.Style()
        self.style.theme_use("clam")

        # Задаємо фон та єдиний шрифт для всього інтерфейсу
        self.style.configure(".", background=self.bg_color, font=("Helvetica", 10))
        self.style.configure("TLabelframe", background=self.bg_color)
        self.style.configure(
            "TLabelframe.Label", background=self.bg_color, font=("Helvetica", 10, "bold")
        )
        self.style.configure("TFrame", background=self.bg_color)
        self.style.configure("TLabel", background=self.bg_color)

        # Налаштування стилю Combobox (Замків)
        self.style.configure("TCombobox", font=("Helvetica", 10))
        # Налаштування випадаючого списку (pop-down menu)
        self.root.option_add("*TCombobox*Listbox.font", ("Helvetica", 10))
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#3498db")
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

        # Стилі для смуг прогресу
        self.style.configure("Prep.Horizontal.TProgressbar", background="#3498db")
        self.style.configure("Wait.Horizontal.TProgressbar", background="#e67e22")
        self.style.configure("Lock.Horizontal.TProgressbar", background="#2ecc71")
        self.style.configure("Barrier.Horizontal.TProgressbar", background="#9b59b6")

        # Параметри системи
        self.max_queue_size = 10
        self.task_queue = queue.Queue(maxsize=self.max_queue_size)
        self.is_running = False
        self.is_paused = False

        self.active_workers_count = 4
        self.producer_delay = 0.4

        # Примітиви синхронізації
        self.barrier = None
        self.active_lock = threading.Lock()
        self.lock_type_name = "Mutex (Мютекс)"

        # Статистика
        self.total_generated = 0
        self.total_processed = 0
        self.total_dropped = 0
        self.total_wait_time = 0.0
        self.start_time = 0.0

        self.worker_ui_elements = []

        self._setup_ui()
        self._sync_all_settings_with_workers()

    def _setup_ui(self):
        main_container = ttk.Frame(self.root, padding=15)
        main_container.pack(fill=tk.BOTH, expand=True)

        title_lbl = ttk.Label(
            main_container,
            text="Лабораторія з паралельного програмування для початківців",
            font=("Helvetica", 16, "bold"),
        )
        title_lbl.pack(pady=(0, 12))

        # Верхні налаштування
        top_frame = ttk.Frame(main_container)
        top_frame.pack(fill=tk.X, pady=5)

        self._build_config_section(top_frame)
        self._build_locks_and_barrier_section(top_frame)

        # Основний блок (Потоки + Лог подій)
        middle_frame = ttk.Frame(main_container)
        middle_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self._build_workers_section(middle_frame)
        self._build_log_section(middle_frame)

        # Нижній блок моніторингу та кнопок
        self._build_monitoring_section(main_container)
        self._build_control_buttons(main_container)

        self._rebuild_worker_ui()

    def _build_config_section(self, parent):
        config_frame = ttk.LabelFrame(parent, text=" ⚙️ Параметри ", padding=10)
        config_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        ttk.Label(config_frame, text="Черга:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.queue_size_spin = ttk.Spinbox(
            config_frame,
            from_=1,
            to=50,
            width=5,
            command=self._on_queue_size_change,
            font=("Helvetica", 10),
        )
        self.queue_size_spin.set(self.max_queue_size)
        self.queue_size_spin.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(config_frame, text="Генератор (с):").grid(
            row=0, column=2, sticky=tk.W, padx=10, pady=5
        )
        self.load_slider = ttk.Scale(
            config_frame,
            from_=2.0,
            to_=0.05,
            value=self.producer_delay,
            command=self._on_load_rate_change,
        )
        self.load_slider.grid(row=0, column=3, sticky=tk.EW, padx=5, pady=5)

        ttk.Label(config_frame, text="Потоки:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.worker_spin = ttk.Spinbox(
            config_frame,
            from_=1,
            to=8,
            width=5,
            command=self._on_workers_count_change,
            font=("Helvetica", 10),
        )
        self.worker_spin.set(self.active_workers_count)
        self.worker_spin.grid(row=1, column=1, padx=5, pady=5)

        config_frame.columnconfigure(3, weight=1)

    def _build_locks_and_barrier_section(self, parent):
        sync_frame = ttk.LabelFrame(parent, text=" 🔒 Синхронізація ", padding=10)
        sync_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        ttk.Label(sync_frame, text="Замок:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)

        self.combo_locks = ttk.Combobox(
            sync_frame, state="readonly", width=42, font=("Helvetica", 10)
        )
        self.combo_locks.grid(row=0, column=1, sticky=tk.EW, padx=5, pady=5)
        self.combo_locks.bind("<<ComboboxSelected>>", self._on_lock_change)

        self.lbl_barrier_info = ttk.Label(
            sync_frame,
            text="",
            font=("Helvetica", 10, "bold"),
            foreground="#8e44ad",
        )
        self.lbl_barrier_info.grid(
            row=1, column=0, columnspan=2, sticky=tk.W, padx=5, pady=5
        )

        sync_frame.columnconfigure(1, weight=1)

    def _build_workers_section(self, parent):
        self.workers_frame = ttk.LabelFrame(
            parent, text=" ⚙️ Потоки (Workers) ", padding=10
        )
        self.workers_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

    def _build_log_section(self, parent):
        log_frame = ttk.LabelFrame(
            parent, text=" 📜 Протокол подій (Event Log) ", padding=10
        )
        log_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        self.txt_log = tk.Text(
            log_frame, font=("Consolas", 9), bg="#ffffff", relief=tk.SOLID, bd=1
        )
        log_scroll = ttk.Scrollbar(log_frame, command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=log_scroll.set)

        self.txt_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_monitoring_section(self, parent):
        stats_frame = ttk.LabelFrame(
            parent, text=" 📊 Моніторинг та Статистика ", padding=10
        )
        stats_frame.pack(fill=tk.X, pady=5)

        self.queue_progressbar = ttk.Progressbar(
            stats_frame, mode="determinate", maximum=self.max_queue_size
        )
        self.queue_progressbar.pack(fill=tk.X, pady=5)

        self.lbl_queue_status = ttk.Label(
            stats_frame,
            text="Черга: 0 / 10 | Заповненість: 0%",
            font=("Helvetica", 10, "bold"),
        )
        self.lbl_queue_status.pack()

        self.lbl_counters = ttk.Label(
            stats_frame,
            text="Згенеровано: 0 | Оброблено: 0 | Втрачено: 0 | Швидкість: 0.0 task/s",
            font=("Helvetica", 10),
        )
        self.lbl_counters.pack(pady=3)

        self.lbl_system_state = ttk.Label(
            stats_frame,
            text="Стан системи: Готовий",
            font=("Helvetica", 11, "bold"),
            foreground="green",
        )
        self.lbl_system_state.pack()

    def _build_control_buttons(self, parent):
        ctrl_bar = ttk.Frame(parent, padding=10)
        ctrl_bar.pack()

        self.btn_start = ttk.Button(
            ctrl_bar, text="Запустити ▶️", command=self.start_simulation
        )
        self.btn_start.pack(side=tk.LEFT, padx=10)

        self.btn_pause = ttk.Button(
            ctrl_bar, text="Пауза ⏸️", command=self.toggle_pause, state=tk.DISABLED
        )
        self.btn_pause.pack(side=tk.LEFT, padx=10)

        self.btn_stop = ttk.Button(
            ctrl_bar, text="Зупинити ⏹️", command=self.stop_simulation, state=tk.DISABLED
        )
        self.btn_stop.pack(side=tk.LEFT, padx=10)

    def _log_event(self, message: str):
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.txt_log.insert(tk.END, log_entry)
        self.txt_log.see(tk.END)

    def _rebuild_worker_ui(self):
        for widget in self.workers_frame.winfo_children():
            widget.destroy()

        self.worker_ui_elements.clear()

        for i in range(self.active_workers_count):
            row = ttk.Frame(self.workers_frame)
            row.pack(fill=tk.X, pady=6, expand=True)

            lbl_id = ttk.Label(
                row, text=f"Worker #{i+1}:", width=12, font=("Helvetica", 10, "bold")
            )
            lbl_id.pack(side=tk.LEFT, padx=(0, 5))

            pbar = ttk.Progressbar(
                row, mode="determinate", style="Prep.Horizontal.TProgressbar"
            )
            pbar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

            lbl_status = ttk.Label(
                row, text="Вільний 💤", width=35, font=("Helvetica", 9)
            )
            lbl_status.pack(side=tk.RIGHT, padx=(5, 0))

            self.worker_ui_elements.append({"pbar": pbar, "label": lbl_status})

    # --- Динамічна синхронізація параметрів ---

    def _sync_all_settings_with_workers(self):
        current_selected = self.combo_locks.get()

        lock_options = [
            "Mutex (Мютекс)",
            "Spinlock (Спінлок)",
            "Прості замки (Simple Locks)",
            "Множинні / Вкладені замки (Nestable Locks)",
            "Рекурсивний замок (Recursive / Re-entrant lock)",
        ]
        self.combo_locks["values"] = lock_options

        if "Spinlock" in current_selected:
            self.combo_locks.current(1)
        elif "Прості" in current_selected or "Simple" in current_selected:
            self.combo_locks.current(2)
        elif "Nestable" in current_selected or "Множинні" in current_selected:
            self.combo_locks.current(3)
        elif "Recursive" in current_selected or "Рекурсивний" in current_selected:
            self.combo_locks.current(4)
        else:
            self.combo_locks.current(0)

        self._on_lock_change(None)
        self.lbl_barrier_info.config(
            text=f"Бар'єр: чекає {self.active_workers_count} потоків"
        )

    def _on_workers_count_change(self):
        try:
            val = int(self.worker_spin.get())
            if val != self.active_workers_count:
                self.active_workers_count = val
                self._rebuild_worker_ui()
                self._sync_all_settings_with_workers()
                self._log_event(
                    f"⚙️ Кількість потоків змінено на {self.active_workers_count}."
                )
        except ValueError:
            pass

    def _on_lock_change(self, event):
        choice = self.combo_locks.get()
        if "Spinlock" in choice:
            self.active_lock = SpinLock()
            self.lock_type_name = "Spinlock"
        elif "Прості" in choice or "Simple" in choice:
            self.active_lock = threading.Lock()
            self.lock_type_name = "Прості замки"
        elif "Nestable" in choice or "Множинні" in choice:
            self.active_lock = NestableLocks(count=2)
            self.lock_type_name = "Множинні / Вкладені замки"
        elif "Recursive" in choice or "Рекурсивний" in choice:
            self.active_lock = threading.RLock()
            self.lock_type_name = "Рекурсивний замок"
        else:
            self.active_lock = threading.Lock()
            self.lock_type_name = "Mutex"

        # Прибираємо синє виділення тексту при виборі
        self.combo_locks.selection_clear()
        self.root.focus()

        if event:
            self._log_event(f"Тип замка змінено на: {self.lock_type_name}")

    def _on_queue_size_change(self):
        try:
            new_size = int(self.queue_size_spin.get())
            self.max_queue_size = new_size

            # Безпечний перенось елементів до нової черги
            old_queue = self.task_queue
            self.task_queue = queue.Queue(maxsize=new_size)

            while not old_queue.empty():
                try:
                    item = old_queue.get_nowait()
                    if not self.task_queue.full():
                        self.task_queue.put_nowait(item)
                    old_queue.task_done()
                except queue.Empty:
                    break

            self.queue_progressbar.config(maximum=new_size)
            self._update_monitoring_ui()
        except ValueError:
            pass

    def _on_load_rate_change(self, val):
        self.producer_delay = float(val)

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.btn_pause.config(text="Продовжити ▶️")
            self._log_event("Симуляція поставлена на ПАУЗУ")
        else:
            self.btn_pause.config(text="Пауза ⏸️")
            self._log_event("Симуляцію ПРОДОВЖЕНО")

    # --- Багатопотокова логіка ---

    def _producer_thread(self):
        while self.is_running:
            if self.is_paused:
                time.sleep(0.1)
                continue

            time.sleep(self.producer_delay)
            self.total_generated += 1
            task_id = self.total_generated

            try:
                self.task_queue.put_nowait(task_id)
                self.root.after(
                    0, self._log_event, f"Producer створив Задачу #{task_id}"
                )
            except queue.Full:
                self.total_dropped += 1
                self.root.after(
                    0,
                    self._log_event,
                    f"🔥 Переповнення! Задачу #{task_id} втрачено",
                )

            self.root.after(0, self._update_monitoring_ui)

    def _worker_thread(self, worker_id: int):
        self.root.after(
            0,
            self._update_worker_status,
            worker_id,
            "Чекає біля Бар'єра ⏳",
            0,
            "Barrier.Horizontal.TProgressbar",
        )
        try:
            self.barrier.wait(timeout=10)
        except (threading.BrokenBarrierError, RuntimeError):
            pass

        while self.is_running:
            if self.is_paused:
                time.sleep(0.1)
                continue

            try:
                if worker_id >= len(self.worker_ui_elements):
                    break

                # Отримання задачі з черги
                task_id = self.task_queue.get(timeout=0.5)

            except queue.Empty:
                if worker_id < len(self.worker_ui_elements):
                    self.root.after(
                        0,
                        self._update_worker_status,
                        worker_id,
                        "Очікування... 💤",
                        0,
                        "Prep.Horizontal.TProgressbar",
                    )
                continue

            # Гарантуємо, що task_done() буде викликано після обробки тільки ОДИН раз
            try:
                # Фаза А: Підготовка
                prep_duration = random.uniform(0.5, 1.0)
                steps = 5
                for step in range(1, steps + 1):
                    while self.is_paused and self.is_running:
                        time.sleep(0.1)
                    if not self.is_running:
                        break
                    time.sleep(prep_duration / steps)
                    progress = (step / steps) * 40
                    self.root.after(
                        0,
                        self._update_worker_status,
                        worker_id,
                        f"Підготовка #{task_id} ⚙️",
                        progress,
                        "Prep.Horizontal.TProgressbar",
                    )

                # Фаза B: Очікування замка
                wait_start = time.time()
                self.root.after(
                    0,
                    self._update_worker_status,
                    worker_id,
                    f"Очікує {self.lock_type_name}... 🛑",
                    40,
                    "Wait.Horizontal.TProgressbar",
                )

                # Критична секція
                if "Рекурсивний" in self.lock_type_name:
                    with self.active_lock:
                        with self.active_lock:
                            self.total_wait_time += time.time() - wait_start
                            self._execute_critical_section(
                                worker_id, task_id, "Рекурсивна КС (Подвійна) 🔐"
                            )
                else:
                    with self.active_lock:
                        self.total_wait_time += time.time() - wait_start
                        self._execute_critical_section(
                            worker_id,
                            task_id,
                            f"Критична секція ({self.lock_type_name}) 🔒",
                        )

                self.root.after(
                    0,
                    self._update_worker_status,
                    worker_id,
                    "Вільний 💤",
                    0,
                    "Prep.Horizontal.TProgressbar",
                )

                self.total_processed += 1

            finally:
                self.task_queue.task_done()
                self.root.after(0, self._update_monitoring_ui)

    def _execute_critical_section(
        self, worker_id: int, task_id: int, label_text: str
    ):
        self.root.after(
            0,
            self._log_event,
            f"Worker #{worker_id+1} захопив {self.lock_type_name} для Задачі #{task_id}",
        )
        crit_duration = random.uniform(0.8, 1.5)
        steps = 6
        for step in range(1, steps + 1):
            while self.is_paused and self.is_running:
                time.sleep(0.1)
            if not self.is_running:
                break
            time.sleep(crit_duration / steps)
            progress = 40 + (step / steps) * 60
            self.root.after(
                0,
                self._update_worker_status,
                worker_id,
                f"{label_text} #{task_id}",
                progress,
                "Lock.Horizontal.TProgressbar",
            )
        self.root.after(
            0,
            self._log_event,
            f"Worker #{worker_id+1} звільнив замок (Задача #{task_id})",
        )

    # --- Оновлення UI ---

    def _update_worker_status(
        self, worker_id: int, status_text: str, progress: float, style_name: str
    ):
        if worker_id < len(self.worker_ui_elements):
            ctrl = self.worker_ui_elements[worker_id]
            ctrl["label"].config(text=status_text)
            ctrl["pbar"].config(style=style_name)
            ctrl["pbar"]["value"] = progress

    def _update_monitoring_ui(self):
        size = self.task_queue.qsize()
        percentage = (
            (size / self.max_queue_size) * 100 if self.max_queue_size > 0 else 0
        )

        elapsed_time = max(time.time() - self.start_time, 0.1)
        throughput = self.total_processed / elapsed_time

        self.queue_progressbar["value"] = size
        self.lbl_queue_status.config(
            text=f"Черга: {size} / {self.max_queue_size} | Заповненість: {percentage:.1f}%"
        )

        self.lbl_counters.config(
            text=f"Згенеровано: {self.total_generated} | Оброблено: {self.total_processed} | Втрачено: {self.total_dropped} | Швидкість: {throughput:.2f} зад/с"
        )

        if self.total_dropped > 0:
            self.lbl_system_state.config(
                text="🔥 КРИТИЧНИЙ СТАН: Втрата задач!", foreground="red"
            )
        elif percentage > 70:
            self.lbl_system_state.config(
                text="⚠️ УВАГА: Накопичення у буфері", foreground="orange"
            )
        else:
            self.lbl_system_state.config(
                text="✅ Стан системи: Збалансований", foreground="green"
            )

    def start_simulation(self):
        self.is_running = True
        self.is_paused = False
        self.total_generated = 0
        self.total_processed = 0
        self.total_dropped = 0
        self.total_wait_time = 0.0
        self.start_time = time.time()

        self.barrier = threading.Barrier(self.active_workers_count)

        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL, text="Пауза ⏸️")
        self.btn_stop.config(state=tk.NORMAL)

        self._log_event("--- СЕСІЯ СИМУЛЯЦІЇ РОЗПОЧАТА ---")
        self._log_event(
            f"Активні параметри: Потоків={self.active_workers_count}, Буфер={self.max_queue_size}, Замок={self.lock_type_name}"
        )

        threading.Thread(target=self._producer_thread, daemon=True).start()

        for i in range(self.active_workers_count):
            threading.Thread(
                target=self._worker_thread, args=(i,), daemon=True
            ).start()

    def stop_simulation(self):
        self.is_running = False
        self.is_paused = False
        if self.barrier:
            self.barrier.abort()
        self.btn_start.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.DISABLED)
        self._log_event("--- СЕСІЮ ЗУПИНЕНО ---")


if __name__ == "__main__":
    root = tk.Tk()
    app = DynamicQueueSimulationApp(root)
    root.mainloop()