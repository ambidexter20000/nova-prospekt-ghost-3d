"""Интерфейс и сюжетные экраны «Призрак Нова Проспект».
Совместим с assets_gen.py и world_builder.py из этого проекта.
"""
from ursina import (
    Entity, Text, Button, Slider, camera, color, destroy, scene,
    Vec3, application, window, invoke, time
)
from ursina.prefabs.first_person_controller import FirstPersonController


class Lobby:
    """Стартовое лобби с вращающимся обзором сцены и рабочими настройками."""

    def __init__(self, on_start, settings):
        self.on_start = on_start
        self.settings = settings
        self.root = Entity(parent=camera.ui)
        self.preview = Entity(parent=scene)
        self.preview_parts = []
        self.angle = 0.0
        self.closed = False
        window.color = color.rgb32(4, 9, 12)
        camera.position = (0, 3, -13)
        camera.rotation = (8, 0, 0)
        camera.fov = settings.get("fov", 85)
        self._build_preview()
        self._build_ui()

    def _build_preview(self):
        # Небольшая самостоятельная композиция, не зависящая от World.
        from ursina import Cube, Plane
        floor = Entity(parent=self.preview, model="plane", scale=(24, 1, 24),
                       texture="white_cube", color=color.rgb32(20, 31, 31),
                       position=(0, -0.15, 0))
        floor.rotation_x = 0
        for x in (-5, 5):
            self.preview_parts.append(Entity(parent=self.preview, model="cube",
                position=(x, 2, 4), scale=(.25, 4, 12),
                color=color.rgb32(35, 48, 48)))
        for z in (0, 4, 8):
            self.preview_parts.append(Entity(parent=self.preview, model="cube",
                position=(0, 4, z), scale=(10, .18, .2),
                color=color.rgb32(55, 75, 74)))
        self.preview_parts.append(Entity(parent=self.preview, model="cube",
            position=(0, 1.4, 7.7), scale=(2.4, 2.8, .25),
            color=color.rgb32(15, 95, 78)))
        self.preview_parts.append(Entity(parent=self.preview, model="sphere",
            position=(0, 2.1, 4), scale=(.55, 1.3, .4),
            color=color.rgba32(100, 220, 170, 100)))
        from ursina import PointLight
        light = PointLight(parent=self.preview, color=color.rgb32(90, 180, 160))
        light.position = (0, 3.5, 2)

    def _label(self, text, y, scale=1.0, color_value=color.white):
        return Text(text, parent=self.root, x=-.86, y=y, scale=scale,
                    color=color_value, origin=(0, 0))

    def _build_ui(self):
        self._label("NOVA PROSPEKT", .39, 2.2, color.rgb32(160, 240, 205))
        self._label("ПРИЗРАК", .29, 1.25, color.rgb32(205, 220, 215))
        self._label("Объект A3  /  Сектор наблюдения 05", .20, .72,
                    color.rgb32(130, 165, 160))
        self.start_button = Button(parent=self.root, text="НАЧАТЬ СМЕНУ",
            x=-.78, y=.02, scale=(.34, .065), color=color.rgb32(25, 100, 78),
            highlight_color=color.rgb32(45, 145, 105), on_click=self.start)
        self._label("WASD — движение   Shift — бег   Ctrl — присесть", -.10, .55)
        self._label("Space — прыжок   F — фонарь   C — звонок Аллану", -.15, .55)
        self._label("E — взаимодействие   1/2/3 — оружие   R — перезарядка", -.20, .55)
        self._label("Esc — меню / пауза", -.25, .55)

        self._label("НАСТРОЙКИ", -.36, .8, color.rgb32(160, 240, 205))
        self._label("Качество теней", -.43, .52)
        self.quality = Slider(parent=self.root, min=0, max=2, default=1,
            step=1, x=-.42, y=-.45, scale=.55)
        self._label("Громкость", -.51, .52)
        self.volume = Slider(parent=self.root, min=0, max=1,
            default=self.settings.get("volume", .7), x=-.42, y=-.53, scale=.55)
        self._label("Чувствительность мыши", -.59, .52)
        self.sensitivity = Slider(parent=self.root, min=.2, max=3,
            default=self.settings.get("sensitivity", 1), x=-.42, y=-.61, scale=.55)
        self._label("FOV", -.67, .52)
        self.fov = Slider(parent=self.root, min=70, max=100,
            default=self.settings.get("fov", 85), x=-.42, y=-.69, scale=.55)
        self.wet_button = Button(parent=self.root,
            text="МОКРЫЙ ПОЛ / ОТРАЖЕНИЯ: ВКЛ",
            x=.48, y=-.44, scale=(.38, .055),
            color=color.rgb32(35, 75, 82), on_click=self.toggle_wet)
        self.wet = self.settings.get("wet", True)
        self._sync_settings()

    def _sync_settings(self):
        self.settings.update({
            "quality": int(round(self.quality.value)),
            "volume": float(self.volume.value),
            "sensitivity": float(self.sensitivity.value),
            "fov": float(self.fov.value),
            "wet": bool(self.wet),
        })
        camera.fov = self.settings["fov"]

    def toggle_wet(self):
        self.wet = not self.wet
        self.wet_button.text = "МОКРЫЙ ПОЛ / ОТРАЖЕНИЯ: " + ("ВКЛ" if self.wet else "ВЫКЛ")
        self._sync_settings()

    def update(self):
        if self.closed:
            return
        self.angle += time.dt * 5.0
        self.preview.rotation_y = self.angle
        self._sync_settings()

    def start(self):
        if self.closed:
            return
        self._sync_settings()
        self.closed = True
        destroy(self.root)
        destroy(self.preview)
        self.on_start(self.settings)

    def destroy(self):
        if not self.closed:
            self.closed = True
            destroy(self.root)
            destroy(self.preview)


class StoryUI:
    """HUD, звонок, журнал Source и финальные экраны."""

    def __init__(self):
        self.root = Entity(parent=camera.ui)
        self.hud = Text("", parent=self.root, x=-.86, y=.46, scale=.72,
                        color=color.rgb32(175, 235, 205))
        self.prompt = Text("", parent=self.root, x=-.5, y=-.34, scale=.8,
                           color=color.white)
        self.panel = None
        self.dialogue_open = False
        self.console_open = False
        self.ending_open = False
        self.call_lines = []
        self.clues = set()
        self.log_lines = []

    def set_hud(self, chapter, objective, health, energy, battery, ammo, weapon):
        self.hud.text = (
            f"NOVA / SOURCE 05     ЭТАП {chapter}/6\n"
            f"{objective}\n"
            f"HEV {int(energy):03d}%   ФОНАРЬ {int(battery):03d}%   "
            f"ЗДОРОВЬЕ {int(health):03d}%\n"
            f"{weapon}  |  {ammo}"
        )

    def set_prompt(self, text):
        self.prompt.text = text

    def add_clue(self, clue_id, message):
        self.clues.add(clue_id)
        self.log_lines.append(f"[EVIDENCE] {message}")
        self.log_lines = self.log_lines[-80:]

    def source_log(self, message):
        self.log_lines.append("[SOURCE] " + message)
        self.log_lines = self.log_lines[-80:]

    def _close_panel(self):
        if self.panel:
            destroy(self.panel)
            self.panel = None
        self.dialogue_open = False
        self.console_open = False
        self.ending_open = False

    def _make_panel(self, title, body, buttons):
        self._close_panel()
        self.panel = Entity(parent=camera.ui, model="quad",
            scale=(1.42, .88), color=color.rgba32(3, 10, 13, 238),
            z=-1)
        Text(title, parent=self.panel, y=.34, origin=(0, 0), scale=1.4,
             color=color.rgb32(150, 240, 195))
        Text(body, parent=self.panel, y=.08, origin=(0, 0), scale=.78,
             color=color.rgb32(210, 225, 218))
        for i, (caption, callback) in enumerate(buttons):
            Button(parent=self.panel, text=caption, y=-.25-i*.12,
                   scale=(.7, .085), color=color.rgb32(25, 82, 68),
                   on_click=callback)

    def open_call(self, callback):
        self.dialogue_open = True
        clues = self.clues
        lines = [
            ("1 — «Аллан, я нашёл следы у камер. Здесь кто-то был».",
             "Ты видел отпечатки? Не трогай их. Проверь сектор A3."),
            ("2 — «Аллан, на мониторах фигура, но коридор пуст».",
             "Тогда камеры не врут. Или врут все одновременно. Ищи запись."),
            ("3 — «Аллан, поле удержания нестабильно. Нужна эвакуация».",
             "До эвакуации отключи питание поля. Терминал в конце коридора."),
        ]
        if "monitor_record" in clues:
            lines[1] = (lines[1][0], "Я получил кадр. Фигура появляется до того, как гаснет свет. Не смотри ей в лицо.")
        if "panel_code" in clues:
            lines[0] = (lines[0][0], "Код с панели совпадает с журналом. Значит, это не случайная поломка.")
        if "lever_trace" in clues:
            lines[2] = (lines[2][0], "Понял. Рычаг должен снять контур. Но если он не сработает — уходи.")
        buttons = []
        for i, (choice, answer) in enumerate(lines, 1):
            def choose(i=i, answer=answer):
                self.source_log(f"CALL ALLAN / option {i}: {answer}")
                self._make_panel("ЗВОНОК: АЛЛАН", answer,
                    [("Продолжить", lambda: self._close_panel())])
                callback(i)
            buttons.append((choice, choose))
        buttons.append(("Завершить звонок", self._close_panel))
        self._make_panel("ЗВОНОК: АЛЛАН", "Связь зашумлена. Выберите реплику:\n\n" +
                         "\n".join(x[0] for x in lines), buttons)

    def open_console(self):
        self.console_open = True
        body = "\n".join(self.log_lines[-18:]) or "[SOURCE] Журнал пуст."
        self._make_panel("SOURCE CONSOLE", body,
                         [("Закрыть", self._close_panel)])

    def show_ending(self, rescued):
        self.ending_open = True
        if rescued:
            title = "КОНЦОВКА I — ЭВАКУАЦИЯ"
            body = ("Контур отключён. Сигнал Аллана пробивается сквозь помехи.\n"
                    "Ты выходишь на поверхность, но на последнем кадре камеры\n"
                    "в отражении мокрого пола остаётся второй силуэт.\n\n"
                    "SOURCE: INCIDENT STATUS — CONTAINMENT FAILED")
        else:
            title = "КОНЦОВКА II — ПОСЛЕДНИЙ КАДР"
            body = ("Терминал принимает команду, но двери остаются заперты.\n"
                    "Система сохраняет последнюю запись наблюдения.\n"
                    "На экране появляется сообщение: «СМЕНА НЕ ОКОНЧЕНА».\n\n"
                    "SOURCE: OPERATOR STATUS — UNKNOWN")
        self._make_panel(title, body, [("Выйти", application.quit)])

    def update(self):
        pass

    def destroy(self):
        self._close_panel()
        destroy(self.root)
