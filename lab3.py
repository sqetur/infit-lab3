import time

IDLE, PIN, MENU, CASH, ERROR = "IDLE", "PIN", "MENU", "CASH", "ERROR"
STATE_NAMES = {
    IDLE: "Ожидание карты",
    PIN: "Ввод ПИН",
    MENU: "Выбор операции",
    CASH: "Выдача наличных",
    ERROR: "Ошибка",
}
INSERT_CARD = "insert_card"      # вставить карту
PIN_OK = "pin_ok"                # ПИН введён верно
PIN_BAD = "pin_bad"              # ПИН введён неверно
WITHDRAW = "withdraw"            # выбрать «Снять наличные»
TAKE_CASH = "take_cash"          # забрать деньги
CANCEL = "cancel"                # отмена
ACK = "ack"                      # подтвердить сообщение об ошибке - повторный ввод ПИН

INPUT_ALPHABET = [INSERT_CARD, PIN_OK, PIN_BAD, WITHDRAW, TAKE_CASH, CANCEL, ACK]
# Таблица переходов
TRANSITIONS = {
    (IDLE, INSERT_CARD): PIN, # карта вставлена, запросить ПИН
    (PIN, PIN_OK): MENU,      # ПИН введён верно, карта остаётся в банкомате
    (PIN, PIN_BAD): ERROR,    # неверный ПИН, ошибка, карта остаётся в банкомате
    (PIN, CANCEL): IDLE,      # отказ от ввода ПИН, карта возвращается
    (MENU, WITHDRAW): CASH,   # выдать деньги, карта остаётся в банкомате
    (MENU, CANCEL): IDLE,     # отказ от операции, карта возвращается
    (CASH, TAKE_CASH): IDLE,  # забрать деньги, карта возвращается
    (ERROR, ACK): PIN,        # повторная попытка ввода ПИН
    (ERROR, CANCEL): IDLE,    # отказ от повтора, карта возвращается
}
# Выходные действия автомата Мура: зависят ТОЛЬКО от состояния
MOORE_OUTPUT = {
    IDLE: "Показать «Вставьте карту»",
    PIN: "Запросить ПИН-код",
    MENU: "Показать меню операций",
    CASH: "Выдать наличные",
    ERROR: "Показать «Неверный ПИН»",
}
# Выходные действия автомата Мили: зависят от (состояние, вход)
MEALY_OUTPUT = {
    (IDLE, INSERT_CARD): "Принять карту, запросить ПИН",
    (PIN, PIN_OK): "Показать меню операций",
    (PIN, PIN_BAD): "Сообщить о неверном ПИН",
    (PIN, CANCEL): "Вернуть карту",
    (MENU, WITHDRAW): "Выдать наличные",
    (MENU, CANCEL): "Вернуть карту",
    (CASH, TAKE_CASH): "Вернуть карту, показать «Заберите карту»",
    (ERROR, ACK): "Повторно запросить ПИН",
    (ERROR, CANCEL): "Вернуть карту",
}
NO_ACTION = "Нет действия"
def print_transition_table():
    print(f"{'Состояние':<18}" + "".join(f"{e:<13}" for e in INPUT_ALPHABET))
    for s in STATE_NAMES:
        row = f"{STATE_NAMES[s]:<18}"
        for e in INPUT_ALPHABET:
            row += f"{TRANSITIONS.get((s, e), '-'):<13}"
        print(row)

# В таблице TRANSITIONS ключ (состояние, событие) -> ОДНО состояние, т.е. из
# любого состояния по любому событию не более одного перехода => это ДКА.
def is_deterministic(transitions_list):
    """transitions_list: список троек (из, событие, в). True, если ДКА."""
    seen = {}
    for src, ev, dst in transitions_list:
        if (src, ev) in seen and seen[(src, ev)] != dst:
            return False
        seen[(src, ev)] = dst
    return True

class MooreMachine:
    """Выход зависит только от текущего состояния."""

    def __init__(self, transitions, outputs, start):
        self.transitions = transitions
        self.outputs = outputs
        self.state = start

    def step(self, event):
        """Перейти в новое состояние по событию (неизвестное событие игнорируется)."""
        self.state = self.transitions.get((self.state, event), self.state)

    def get_output(self):
        """Действие, соответствующее ТЕКУЩЕМУ состоянию."""
        return self.outputs[self.state]

class MealyMachine:
    """Выход зависит от состояния и входного события."""
    def __init__(self, transitions, outputs, start):
        self.transitions = transitions
        self.outputs = outputs
        self.state = start

    def process(self, event):
        """Меняет состояние и сразу возвращает действие."""
        key = (self.state, event)
        action = self.outputs.get(key, NO_ACTION)
        self.state = self.transitions.get(key, self.state)
        return action
    
SCENARIO = [
    INSERT_CARD, PIN_OK, WITHDRAW, TAKE_CASH,     # успешное снятие
    INSERT_CARD, PIN_OK, CANCEL,                  # отмена в меню
    INSERT_CARD, PIN_BAD, ACK, PIN_OK, CANCEL,    # неверный ПИН, повтор, отмена
]

def run_moore(events):
    m = MooreMachine(TRANSITIONS, MOORE_OUTPUT, IDLE)
    out = None
    for e in events:
        m.step(e)
        out = m.get_output()
    return out

def run_mealy(events):
    m = MealyMachine(TRANSITIONS, MEALY_OUTPUT, IDLE)
    out = None
    for e in events:
        out = m.process(e)
    return out

def benchmark(repeats=10_000, rounds=5):
    events = SCENARIO * repeats
    best = {}
    for name, fn in (("Мур", run_moore), ("Мили", run_mealy)):
        times = []
        for _ in range(rounds):
            t0 = time.perf_counter()
            fn(events)
            times.append(time.perf_counter() - t0)
        best[name] = min(times)
    print(f"Событий на вход каждому автомату: {len(events)} "
          f"({repeats} повторов сценария из {len(SCENARIO)} событий)")
    for name, t in best.items():
        print(f"  {name}: {t:.4f} с (лучшее из {rounds} запусков)")
    faster = min(best, key=best.get)
    print(f"  Быстрее сработал автомат: {faster}")

# ----------------------------------------------------------------------------
# нормальный алгоритм Маркова
# задача: сумма снятия задана в двоичном виде (рубли); перевести её в
# палочки(унарную запись), где одна палочка = 1 рубль.
class MarkovAlgorithm:
    """Нормальный алгоритм Маркова: список правил (левая, правая, финальное?).
    На каждом шаге берётся первое по порядку применимое правило и заменяется
    его самое левое вхождение в строке. Если правило финальное - остановка.
    Если применимых правил нет - тоже остановка."""

    def __init__(self, rules):
        self.rules = rules

    def run(self, word, trace=False, max_steps=1_000_000):
        steps = 0
        if trace:
            print(f"   начало: '{word}'")
        while steps < max_steps:
            for i, (left, right, final) in enumerate(self.rules, 1):
                pos = word.find(left)           # самое левое вхождение
                if pos != -1:
                    word = word[:pos] + right + word[pos + len(left):]
                    steps += 1
                    if trace:
                        print(f"   шаг {steps:>2}, правило {i}: '{word}'")
                    if final:
                        return word, steps
                    break
            else:
                return word, steps              # ни одно правило не подошло
        raise RuntimeError("Превышено максимальное число шагов")

BIN_TO_STICKS = MarkovAlgorithm([
    ("|0", "0||", False),   # 1) палочка проходит через 0 и удваивается
    ("1", "0|", False),     # 2) единица -> ноль + палочка
    ("0", "", False),       # 3) нули удаляются
])
def demo_markov():
    for number in ["101", "1100", "0", "11111"]:
        print(f"Двоичная сумма {number} (= {int(number, 2)} руб.)")
        result, steps = BIN_TO_STICKS.run(number, trace=(number == "101"))
        print(f"   результат: '{result}' ({len(result)} палочек), шагов: {steps}")
        assert len(result) == int(number, 2) and set(result) <= {"|"}

# ----------------------------------------------------------------------------
if __name__ == "__main__":
    print("=== Таблица переходов ===")
    print_transition_table()

    print("\n=== ДКА или НКА? ===")
    triples = [(s, e, d) for (s, e), d in TRANSITIONS.items()]
    print("Автомат детерминированный (ДКА):", is_deterministic(triples))

    print("\n=== Демонстрация Мура и Мили ===")
    moore = MooreMachine(TRANSITIONS, MOORE_OUTPUT, IDLE)
    mealy = MealyMachine(TRANSITIONS, MEALY_OUTPUT, IDLE)
    print(f"Мур, старт: {moore.get_output()}")

    for ev in [INSERT_CARD, PIN_OK, WITHDRAW, TAKE_CASH]:
        moore.step(ev)
        print(f"{ev:<12} | Мур: {moore.get_output():<40} | Мили: {mealy.process(ev)}")

    print("\n=== Сравнение времени ===")
    benchmark()

    print("\n=== Нормальный алгоритм Маркова ===")
    demo_markov()