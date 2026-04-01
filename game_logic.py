# game_logic.py
import random
import copy

class Ship:
    def __init__(self, length, cells=None):
        self.length = length
        self.cells = cells if cells else []  # list of (x, y)

class Board:
    SIZE = 10
    EMPTY = ' '
    SHIP = 'S'
    HIT = 'H'
    MISS = 'M'

    def __init__(self):
        self.grid = [[self.EMPTY for _ in range(self.SIZE)] for _ in range(self.SIZE)]
        self.ships = []

    def can_place_ship(self, ship, x, y, orientation):
        """Проверка, можно ли разместить корабль с началом в (x, y), ориентация 'h' или 'v'."""
        cells = []
        if orientation == 'h':
            if y + ship.length > self.SIZE:
                return False
            for i in range(ship.length):
                cells.append((x, y + i))
        else:  # 'v'
            if x + ship.length > self.SIZE:
                return False
            for i in range(ship.length):
                cells.append((x + i, y))

        # Проверка, что клетки свободны и нет соседей (касание углами запрещено)
        for (cx, cy) in cells:
            if self.grid[cx][cy] != self.EMPTY:
                return False
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < self.SIZE and 0 <= ny < self.SIZE:
                        if self.grid[nx][ny] == self.SHIP:
                            return False
        return True

    def place_ship(self, ship, x, y, orientation):
        if not self.can_place_ship(ship, x, y, orientation):
            return False
        cells = []
        if orientation == 'h':
            for i in range(ship.length):
                cells.append((x, y + i))
        else:
            for i in range(ship.length):
                cells.append((x + i, y))
        ship.cells = cells
        for (cx, cy) in cells:
            self.grid[cx][cy] = self.SHIP
        self.ships.append(ship)
        return True

    def remove_all_ships(self):
        self.grid = [[self.EMPTY for _ in range(self.SIZE)] for _ in range(self.SIZE)]
        self.ships = []

    def auto_place(self, ship_lengths):
        """Автоматическая расстановка кораблей заданных длин."""
        self.remove_all_ships()
        ships = [Ship(length) for length in ship_lengths]
        for ship in ships:
            placed = False
            attempts = 0
            while not placed and attempts < 1000:
                orientation = random.choice(['h', 'v'])
                x = random.randint(0, self.SIZE - 1)
                y = random.randint(0, self.SIZE - 1)
                if self.can_place_ship(ship, x, y, orientation):
                    self.place_ship(ship, x, y, orientation)
                    placed = True
                attempts += 1
            if not placed:
                # Не удалось расставить – рекурсивно пробуем заново (просто рекурсия)
                return self.auto_place(ship_lengths)
        return self.ships

    def apply_shot(self, x, y, result):
        """Применить результат выстрела к полю (своего или врага)"""
        if result in ('hit', 'kill'):
            self.grid[x][y] = self.HIT
        elif result == 'miss':
            self.grid[x][y] = self.MISS

    def to_dict(self):
        """Преобразует поле в список списков строк для передачи на сервер (формат ships)."""
        # Формат для сервера: список кораблей, каждый с полями 'cells' и 'length'
        return [{'length': ship.length, 'cells': ship.cells} for ship in self.ships]

    def from_dict(self, ships_data):
        """Загружает корабли из данных сервера (полученных при state) и обновляет grid."""
        self.remove_all_ships()
        for ship_info in ships_data:
            ship = Ship(ship_info['length'], ship_info['cells'])
            self.ships.append(ship)
            for (x, y) in ship.cells:
                self.grid[x][y] = self.SHIP

    def merge_state(self, my_field, enemy_field):
        """Обновить поля из данных, полученных от сервера (массивы 10x10 с символами)."""
        for i in range(self.SIZE):
            for j in range(self.SIZE):
                # Для своего поля: сохраняем корабли, но обновляем попадания/промахи
                # Для вражеского: просто заполняем
                pass  # Будет использоваться в игровом окне отдельно

class GameController:
    def __init__(self, token, game_id, player_id):
        self.token = token
        self.game_id = game_id
        self.player_id = player_id
        self.my_board = Board()
        self.enemy_board = Board()
        self.current_turn = None
        self.status = None
        self.winner = None
        self.polling = True

    def update_state(self, state_data):
        """Обновляет внутреннее состояние из данных API."""
        game = state_data['game']
        self.status = game['status']
        self.current_turn = game['current_turn']
        self.winner = game['winner_id']

        # Преобразуем my_field и enemy_field из массивов символов
        # my_field – это список списков, где каждый элемент символ (S, H, M, ' ')
        # enemy_field – аналогично
        my_field_data = state_data['my_field']
        enemy_field_data = state_data['enemy_field']

        # Восстанавливаем свои корабли? Но сервер возвращает только символы, без информации о структуре кораблей.
        # Для отображения нам достаточно символов, но для логики (авто-расстановка) не нужно.
        # Мы будем хранить эти массивы для отрисовки.
        self.my_grid = my_field_data
        self.enemy_grid = enemy_field_data

    def is_my_turn(self):
        return self.status == 'active' and self.current_turn == self.player_id

    def is_game_finished(self):
        return self.status == 'finished'