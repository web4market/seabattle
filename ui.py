# ui.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import api
import game_logic
from auth_storage import AuthStorage


class BattleShipApp:
    def __init__(self):
        # Сначала создаём root
        self.root = tk.Tk()
        self.root.title("Морской бой")

        # Затем инициализируем остальные переменные
        self.token = None
        self.user_id = None
        self.username = None
        self.current_game_id = None
        self.game_controller = None
        self.poll_thread = None
        self.games_poll_thread = None
        self.stop_polling = False
        self.auth_storage = AuthStorage()

        # Проверяем сохранённую авторизацию
        self.check_saved_auth()

        # Запускаем главный цикл
        self.root.mainloop()

    def check_saved_auth(self):
        """Проверяет сохранённую авторизацию"""
        saved = self.auth_storage.load_auth()
        if saved:
            self.token = saved.get('token')
            self.user_id = saved.get('user_id')
            self.username = saved.get('username')

            # Проверяем, что токен ещё валиден (делаем тестовый запрос)
            try:
                resp = api.get_users(self.token)
                if resp.get('success'):
                    self.show_user_list()
                    return
                else:
                    # Токен невалиден, очищаем
                    self.auth_storage.clear_auth()
            except:
                # Ошибка сети или токен невалиден
                self.auth_storage.clear_auth()

        # Если нет сохранённой авторизации или она невалидна
        self.show_auth()

    def show_auth(self):
        """Показывает окно авторизации"""
        self.clear_window()
        frame = tk.Frame(self.root)
        frame.pack(padx=20, pady=20)

        tk.Label(frame, text="Морской бой", font=('Arial', 20)).grid(row=0, column=0, columnspan=2, pady=10)

        tk.Label(frame, text="Логин:").grid(row=1, column=0, sticky='e')
        self.entry_login = tk.Entry(frame)
        self.entry_login.grid(row=1, column=1)

        tk.Label(frame, text="Пароль:").grid(row=2, column=0, sticky='e')
        self.entry_password = tk.Entry(frame, show='*')
        self.entry_password.grid(row=2, column=1)

        btn_frame = tk.Frame(frame)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=10)
        tk.Button(btn_frame, text="Вход", command=self.do_login).pack(side='left', padx=5)
        tk.Button(btn_frame, text="Регистрация", command=self.do_register).pack(side='left', padx=5)

    def clear_window(self):
        """Очищает окно от всех виджетов"""
        for widget in self.root.winfo_children():
            widget.destroy()

    def do_login(self):
        """Обработка входа"""
        username = self.entry_login.get()
        password = self.entry_password.get()
        if not username or not password:
            messagebox.showerror("Ошибка", "Заполните поля")
            return
        try:
            resp = api.login(username, password)
            if resp.get('success'):
                self.token = resp['token']
                self.user_id = resp['user_id']
                self.username = resp['username']

                # Сохраняем авторизацию
                self.auth_storage.save_auth(self.token, self.user_id, self.username)

                self.show_user_list()
            else:
                messagebox.showerror("Ошибка", resp.get('message', 'Неизвестная ошибка'))
        except api.APIError as e:
            messagebox.showerror("Ошибка сети", str(e))

    def do_register(self):
        """Обработка регистрации"""
        username = self.entry_login.get()
        password = self.entry_password.get()
        if not username or not password:
            messagebox.showerror("Ошибка", "Заполните поля")
            return
        try:
            resp = api.register(username, password)
            if resp.get('success'):
                self.token = resp['token']
                self.user_id = resp['user_id']
                self.username = resp['username']

                # Сохраняем авторизацию
                self.auth_storage.save_auth(self.token, self.user_id, self.username)

                messagebox.showinfo("Успех", "Регистрация выполнена")
                self.show_user_list()
            else:
                messagebox.showerror("Ошибка", resp.get('message'))
        except api.APIError as e:
            messagebox.showerror("Ошибка сети", str(e))

    def show_user_list(self):
        """Показывает список пользователей и активные игры"""
        self.clear_window()
        frame = tk.Frame(self.root)
        frame.pack(padx=20, pady=20)

        tk.Label(frame, text=f"Добро пожаловать, {self.username}!", font=('Arial', 14)).pack(pady=5)

        # Создаём вкладки
        self.notebook = ttk.Notebook(frame)
        self.notebook.pack(fill='both', expand=True, pady=10)

        # Вкладка "Новая игра"
        new_game_frame = ttk.Frame(self.notebook)
        self.notebook.add(new_game_frame, text="Новая игра")

        tk.Label(new_game_frame, text="Выберите соперника для игры:").pack(pady=5)

        self.user_listbox = tk.Listbox(new_game_frame, height=10, width=30)
        self.user_listbox.pack(pady=5)

        tk.Button(new_game_frame, text="Создать игру", command=self.create_game).pack(pady=10)

        # Вкладка "Активные игры"
        active_frame = ttk.Frame(self.notebook)
        self.notebook.add(active_frame, text="Активные игры")

        self.games_listbox = tk.Listbox(active_frame, height=10, width=40)
        self.games_listbox.pack(pady=5)

        btn_frame = tk.Frame(active_frame)
        btn_frame.pack()
        tk.Button(btn_frame, text="Присоединиться к игре", command=self.join_game).pack(side='left', padx=5)
        tk.Button(btn_frame, text="Обновить список", command=self.refresh_active_games).pack(side='left', padx=5)

        # Кнопка выхода
        tk.Button(frame, text="Выйти", command=self.logout).pack(pady=10)

        # Загружаем список пользователей и активных игр
        self.load_users()
        self.refresh_active_games()

        # Запускаем периодическое обновление активных игр
        self.stop_polling = False
        self.start_active_games_polling()

    def load_users(self):
        """Загружает список пользователей"""
        try:
            resp = api.get_users(self.token)
            if resp.get('success'):
                self.user_listbox.delete(0, tk.END)
                self.users = {}
                for u in resp['users']:
                    display = f"{u['username']} (id:{u['id']})"
                    self.user_listbox.insert(tk.END, display)
                    self.users[display] = u['id']
        except api.APIError as e:
            messagebox.showerror("Ошибка", str(e))

    def refresh_active_games(self):
        """Обновляет список активных игр"""
        try:
            resp = api.get_active_games(self.token)
            if resp.get('success'):
                self.games_listbox.delete(0, tk.END)
                self.active_games = {}
                for game in resp['games']:
                    # Определяем соперника
                    if game['player1_id'] == self.user_id:
                        opponent_name = game['player2_name'] or 'ожидание'
                    else:
                        opponent_name = game['player1_name']

                    display = f"Игра #{game['id']} с {opponent_name} - {game['display_status']}"
                    self.games_listbox.insert(tk.END, display)
                    self.active_games[display] = game['id']
        except api.APIError as e:
            print(f"Ошибка загрузки игр: {e}")

    def start_active_games_polling(self):
        """Запускает периодическое обновление активных игр"""

        def poll():
            while not self.stop_polling:
                self.root.after(0, self.refresh_active_games)
                time.sleep(5)

        self.games_poll_thread = threading.Thread(target=poll, daemon=True)
        self.games_poll_thread.start()

    def join_game(self):
        """Присоединиться к выбранной игре"""
        selection = self.games_listbox.curselection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите игру")
            return

        selected = self.games_listbox.get(selection[0])
        game_id = self.active_games[selected]
        self.current_game_id = game_id
        self.start_game()

    def create_game(self):
        """Создание новой игры"""
        selection = self.user_listbox.curselection()
        if not selection:
            messagebox.showerror("Ошибка", "Выберите соперника")
            return
        selected = self.user_listbox.get(selection[0])
        opponent_id = self.users[selected]
        try:
            resp = api.create_game(self.token, opponent_id)
            if resp.get('success'):
                self.current_game_id = resp['game_id']
                messagebox.showinfo("Успех", f"Игра создана (ID: {self.current_game_id})")
                self.show_ship_placement()
            else:
                messagebox.showerror("Ошибка", resp.get('message'))
        except api.APIError as e:
            messagebox.showerror("Ошибка сети", str(e))

    def show_ship_placement(self):
        """Показывает окно расстановки кораблей"""
        self.clear_window()
        frame = tk.Frame(self.root)
        frame.pack(padx=20, pady=20)

        tk.Label(frame, text="Расстановка кораблей", font=('Arial', 14)).pack()
        tk.Label(frame, text="Вы можете расставить корабли вручную или автоматически.").pack()

        # Канва для рисования поля
        self.placement_canvas = tk.Canvas(frame, width=300, height=300, bg='white')
        self.placement_canvas.pack(pady=10)

        self.placement_board = game_logic.Board()
        self.placement_board.auto_place([4, 3, 3, 2, 2, 2, 1, 1, 1, 1])  # классический набор
        self.draw_placement_board()

        btn_frame = tk.Frame(frame)
        btn_frame.pack()
        tk.Button(btn_frame, text="Авторасстановка", command=self.auto_place).pack(side='left', padx=5)
        tk.Button(btn_frame, text="Отправить расстановку", command=self.send_ships).pack(side='left', padx=5)
        tk.Button(btn_frame, text="Назад", command=self.show_user_list).pack(side='left', padx=5)

    def draw_placement_board(self):
        """Рисует поле для расстановки кораблей"""
        self.placement_canvas.delete("all")
        cell_size = 30
        board = self.placement_board
        for i in range(10):
            for j in range(10):
                x1 = j * cell_size
                y1 = i * cell_size
                x2 = x1 + cell_size
                y2 = y1 + cell_size
                color = "lightblue" if board.grid[i][j] == board.EMPTY else "darkblue"
                self.placement_canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="gray")
                if board.grid[i][j] == board.SHIP:
                    self.placement_canvas.create_text(x1 + cell_size // 2, y1 + cell_size // 2, text="■",
                                                      font=('Arial', 16), fill="white")

    def auto_place(self):
        """Автоматическая расстановка кораблей"""
        self.placement_board.auto_place([4, 3, 3, 2, 2, 2, 1, 1, 1, 1])
        self.draw_placement_board()

    def send_ships(self):
        """Отправляет расстановку кораблей на сервер"""
        ships_data = self.placement_board.to_dict()
        try:
            resp = api.set_ships(self.token, self.current_game_id, ships_data)
            if resp.get('success'):
                # После установки кораблей переходим к ожиданию игры
                self.start_game()
            else:
                messagebox.showerror("Ошибка", resp.get('message'))
        except api.APIError as e:
            messagebox.showerror("Ошибка сети", str(e))

    def start_game(self):
        """Запускает игровой процесс"""
        self.clear_window()
        self.game_controller = game_logic.GameController(self.token, self.current_game_id, self.user_id)

        # Создаём игровое окно с двумя полями
        self.game_frame = tk.Frame(self.root)
        self.game_frame.pack(padx=20, pady=20)

        # Поле игрока
        self.my_board_canvas = tk.Canvas(self.game_frame, width=300, height=300, bg='white')
        self.my_board_canvas.grid(row=0, column=0, padx=10, pady=10)
        tk.Label(self.game_frame, text="Ваше поле").grid(row=1, column=0)

        # Поле противника
        self.enemy_board_canvas = tk.Canvas(self.game_frame, width=300, height=300, bg='white')
        self.enemy_board_canvas.grid(row=0, column=1, padx=10, pady=10)
        tk.Label(self.game_frame, text="Поле противника").grid(row=1, column=1)

        self.status_label = tk.Label(self.game_frame, text="Ожидание начала игры...", font=('Arial', 12))
        self.status_label.grid(row=2, column=0, columnspan=2, pady=10)

        # Кнопки управления
        button_frame = tk.Frame(self.game_frame)
        button_frame.grid(row=3, column=0, columnspan=2, pady=10)

        tk.Button(button_frame, text="Сдаться", command=self.forfeit_game,
                  bg="red", fg="white").pack(side='left', padx=10)
        tk.Button(button_frame, text="Выйти в меню", command=self.exit_to_menu).pack(side='left', padx=10)

        # Запускаем поток polling
        self.stop_polling = False
        self.poll_thread = threading.Thread(target=self.poll_game_state, daemon=True)
        self.poll_thread.start()

        # Привязываем клики по полю противника
        self.enemy_board_canvas.bind("<Button-1>", self.on_enemy_click)

    def poll_game_state(self):
        """Периодически опрашивает состояние игры"""
        while not self.stop_polling:
            try:
                state = api.get_game_state(self.token, self.current_game_id)
                if state.get('success'):
                    self.game_controller.update_state(state)
                    # Обновляем UI в главном потоке
                    self.root.after(0, self.update_game_ui)
                else:
                    break
            except Exception as e:
                print("Polling error:", e)
            time.sleep(2)

    def update_game_ui(self):
        """Обновляет интерфейс игры"""
        if not hasattr(self.game_controller, 'my_grid'):
            return
        self.draw_board(self.my_board_canvas, self.game_controller.my_grid)
        self.draw_board(self.enemy_board_canvas, self.game_controller.enemy_grid)

        if self.game_controller.is_game_finished():
            winner_name = "Вы" if self.game_controller.winner == self.user_id else "Противник"
            self.status_label.config(text=f"Игра окончена! Победитель: {winner_name}")
            self.stop_polling = True
            # Разблокируем кнопку "Выйти в меню"
        elif self.game_controller.is_my_turn():
            self.status_label.config(text="Ваш ход! Кликните по полю противника.")
            # Включаем клики
            self.enemy_board_canvas.bind("<Button-1>", self.on_enemy_click)
        else:
            self.status_label.config(text="Ход противника. Ожидайте...")
            # Отключаем клики
            self.enemy_board_canvas.unbind("<Button-1>")

    def draw_board(self, canvas, grid):
        """Рисует игровое поле"""
        canvas.delete("all")
        cell_size = 30
        for i in range(10):
            for j in range(10):
                x1 = j * cell_size
                y1 = i * cell_size
                x2 = x1 + cell_size
                y2 = y1 + cell_size
                symbol = grid[i][j]
                if symbol == 'S':
                    color = "darkblue"
                    text = "■"
                elif symbol == 'H':
                    color = "red"
                    text = "X"
                elif symbol == 'M':
                    color = "gray"
                    text = "."
                else:
                    color = "lightblue"
                    text = ""
                canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="gray")
                if text:
                    canvas.create_text(x1 + cell_size // 2, y1 + cell_size // 2, text=text, font=('Arial', 16),
                                       fill="white")

    def on_enemy_click(self, event):
        """Обработка клика по полю противника"""
        if not self.game_controller.is_my_turn():
            messagebox.showinfo("Не ваш ход", "Подождите, пока противник сделает ход.")
            return

        cell_size = 30
        col = event.x // cell_size
        row = event.y // cell_size
        if 0 <= row < 10 and 0 <= col < 10:
            # Проверяем, не стреляли ли уже в эту клетку
            if self.game_controller.enemy_grid[row][col] != ' ':
                messagebox.showinfo("Инфо", "Вы уже стреляли в эту клетку.")
                return

            try:
                resp = api.make_move(self.token, self.current_game_id, row, col)
                if resp.get('success'):
                    self.status_label.config(text="Ход отправлен, ожидайте ответа...")
                    # Временно отключаем клики
                    self.enemy_board_canvas.unbind("<Button-1>")
                else:
                    messagebox.showerror("Ошибка", resp.get('message'))
            except api.APIError as e:
                messagebox.showerror("Ошибка сети", str(e))

    def forfeit_game(self):
        """Принудительное завершение игры (сдача)"""
        if messagebox.askyesno("Подтверждение", "Вы уверены, что хотите сдаться?"):
            try:
                resp = api.forfeit_game(self.token, self.current_game_id)
                if resp.get('success'):
                    messagebox.showinfo("Игра завершена", "Вы сдались. Игра окончена.")
                    self.stop_polling = True
                    self.show_user_list()
                else:
                    messagebox.showerror("Ошибка", resp.get('message'))
            except api.APIError as e:
                messagebox.showerror("Ошибка сети", str(e))

    def exit_to_menu(self):
        """Выход в меню без завершения игры"""
        if messagebox.askyesno("Выход", "Выйти в меню? Игра останется активной."):
            self.stop_polling = True
            self.show_user_list()

    def logout(self):
        """Выход из аккаунта"""
        self.auth_storage.clear_auth()
        self.stop_polling = True
        self.token = None
        self.user_id = None
        self.username = None
        self.current_game_id = None
        self.show_auth()