"""Главный модуль игры «Призрак Нова Проспект» (Python 3.12 / Ursina 9)."""
import math
import os
import traceback
import random

from ursina import (
    Ursina, Entity, Vec3, Vec2, camera, color, time, held_keys, mouse,
    window, application, destroy, invoke, DirectionalLight, SpotLight,
    Audio, Text, scene
)
from ursina.prefabs.first_person_controller import FirstPersonController

import assets_gen
import world_builder
from story_ui import Lobby, StoryUI


ERROR_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "error.log")


def log_error(message):
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as stream:
            stream.write(message.rstrip() + "\n")
    except OSError:
        pass


class NovaGame:
    def __init__(self):
        self.app = Ursina()
        window.title = "Призрак Нова Проспект"
        window.borderless = False
        window.exit_button.visible = False
        window.fps_counter.enabled = True
        self.settings = {"quality": 1, "wet": True, "sensitivity": 1.0,
                         "volume": .7, "fov": 85}
        self.lobby = Lobby(self.start_game, self.settings)
        self.game_started = False
        self.paused = False
        self.story = None
        self.world = None
        self.player = None
        self.weapon = None
        self.weapon_index = 1
        self.weapon_names = {1: "МОНТИРОВКА", 2: "9 ММ", 3: "ДРОБОВИК"}
        self.ammo = {1: "∞", 2: "12 / 48", 3: "6 / 24"}
        self.reloading = False
        self.health = 100.0
        self.energy = 100.0
        self.battery = 100.0
        self.flash_on = False
        self.elapsed = 0.0
        self.chapter = 1
        self.objective = "Найти источник следов в секторе A3."
        self.found = set()
        self.call_choice = None
        self.anomaly_timer = 0.0
        self.anomaly_active = False
        self.enemy = None
        self.interact_text = ""
        self.sounds = {}
        self._old_mouse_sensitivity = None
        self.app.run()

    def start_game(self, settings):
        self.settings = settings
        self.game_started = True
        try:
            self.world = world_builder.World()
            # У собранных мешей World нет Panda/Ursina collider; отдельная
            # невидимая плита не даёт FirstPersonController провалиться сквозь пол.
            self.ground_collider = Entity(model="cube", position=(0, -.22, 38),
                scale=(12.1, .24, 80.2), collider="box", visible=False)
            self.world.set_quality(int(self.settings["quality"]))
            self.world.set_wet(bool(self.settings["wet"]))
            self.sounds = assets_gen.load_sounds(self.app.loader)
            for sound in self.sounds.values():
                sound.setVolume(float(self.settings["volume"]))
            self.story = StoryUI()
            self.player = FirstPersonController(position=(0, 1, -0.5),
                speed=4, gravity=0.8, jump_height=1.4)
            self.player.cursor.visible = False
            self.player.mouse_sensitivity = Vec2(
                .4 * self.settings["sensitivity"],
                .4 * self.settings["sensitivity"])
            self.player.camera_pivot.y = 1.65
            camera.fov = self.settings["fov"]
            self._make_weapon()
            self._make_flashlight_ui()
            self._make_anomaly()
            self.story.source_log("BOOT: NOVA PROSPEKT / CAM 05")
            self.story.source_log("HEV suit online. Audio channel: ALLAN.")
            mouse.locked = True
        except Exception:
            log_error(traceback.format_exc())
            raise

    def _make_weapon(self):
        self.weapon_root = Entity(parent=camera, position=(.48, -.42, .78),
                                  rotation=(0, 0, 0))
        self.weapons = {}
        # Монтажные модели — простые геометрические формы от первого лица.
        self.weapons[1] = Entity(parent=self.weapon_root)
        Entity(parent=self.weapons[1], model="cube", scale=(.09, .09, .75),
               rotation_z=8, color=color.rgb32(105, 112, 105))
        Entity(parent=self.weapons[1], model="cube", position=(0, -.06, .05),
               scale=(.16, .08, .18), color=color.rgb32(65, 70, 67))
        self.weapons[2] = Entity(parent=self.weapon_root)
        Entity(parent=self.weapons[2], model="cube", scale=(.13, .12, .42),
               color=color.rgb32(28, 33, 35))
        Entity(parent=self.weapons[2], model="cube", position=(0, -.1, -.02),
               scale=(.1, .2, .12), color=color.rgb32(45, 48, 48))
        self.weapons[3] = Entity(parent=self.weapon_root)
        Entity(parent=self.weapons[3], model="cube", scale=(.16, .15, .68),
               color=color.rgb32(45, 48, 42))
        Entity(parent=self.weapons[3], model="cube", position=(0, -.1, -.12),
               scale=(.13, .22, .18), color=color.rgb32(70, 60, 48))
        self.select_weapon(1)

    def _make_flashlight_ui(self):
        self.flash_label = Text("F  ФОНАРЬ: ВЫКЛ", parent=camera.ui,
                                x=.55, y=.45, scale=.65,
                                color=color.rgb32(190, 220, 190))

    def _make_anomaly(self):
        self.enemy = self.world.figure(0, 29)
        self.enemy.enabled = False

    def select_weapon(self, index):
        self.weapon_index = index
        if hasattr(self, "weapons"):
            for key, entity in self.weapons.items():
                entity.enabled = key == index

    def _play(self, name):
        sound = self.sounds.get(name)
        if sound:
            sound.setVolume(float(self.settings["volume"]))
            sound.play()

    def _distance(self, point):
        return (self.player.position - point).length()

    def _near(self, point, radius=2.0):
        return self._distance(point) <= radius

    def _move_player(self):
        # FirstPersonController выполняет базовое движение; дополнительно
        # ограничиваем координаты геометрией solids из World.
        p = self.player.position
        old_x, old_z = p.x, p.z
        speed = 4.0
        running = held_keys["shift"] and self.energy > 0
        crouching = held_keys["control"]
        if running:
            speed = 7.0
            self.energy = max(0, self.energy - 24 * time.dt)
        else:
            self.energy = min(100, self.energy + 13 * time.dt)
        self.player.speed = 2.1 if crouching else speed
        if crouching:
            self.player.camera_pivot.y = 1.0
        else:
            self.player.camera_pivot.y = 1.65
        self.player.mouse_sensitivity = Vec2(
            .4 * self.settings["sensitivity"],
            .4 * self.settings["sensitivity"])
        p.x = max(-5.65, min(5.65, p.x))
        p.z = max(-1.5, min(77.0, p.z))
        for a, b, c, d in self.world.solids:
            if a - .38 < p.x < b + .38 and c - .38 < p.z < d + .38:
                # Выталкиваем игрока через ближайшую грань прямоугольной коллизии.
                candidates = (
                    (abs(p.x - (a - .39)), a - .39, "x"),
                    (abs((b + .39) - p.x), b + .39, "x"),
                    (abs(p.z - (c - .39)), c - .39, "z"),
                    (abs((d + .39) - p.z), d + .39, "z"),
                )
                _, edge, axis = min(candidates, key=lambda item: item[0])
                if axis == "x":
                    p.x = edge
                else:
                    p.z = edge

    def _stage_update(self):
        z = self.player.z
        if self.chapter == 1 and "footprints" in self.found:
            self.chapter = 2
            self.objective = "Пройти душевую и исследовать щиток на стене."
            self.story.source_log("A3: biological traces logged.")
        if self.chapter == 2 and "panel_code" in self.found:
            self.chapter = 3
            self.objective = "Добраться до комнаты наблюдения и изучить мониторы."
            self.world.open_door("watch")
        if self.chapter == 3 and "monitor_record" in self.found:
            self.chapter = 4
            self.objective = "Проверить технический коридор. Найти след у рычага."
            self.world.show_ghost_on_monitors()
            self.world.open_door("tech")
        if self.chapter == 4 and "lever_trace" in self.found:
            self.chapter = 5
            self.objective = "Отключить силовое поле рычагом."
        if self.chapter == 5 and "field_disabled" in self.found:
            self.chapter = 6
            self.objective = "Дойти до терминала и выбрать судьбу объекта."
        if self.chapter == 6 and self._near(self.world.points["terminal"], 2.2):
            self.story.set_prompt("E — активировать финальный терминал")
        if z > 76.5 and self.chapter < 6:
            self.player.z = 76.0

    def _interactions(self):
        prompt = ""
        if self._near(self.world.points["clue"], 2.0) and "footprints" not in self.found:
            prompt = "E — изучить отпечатки"
        elif self._near(self.world.points["panel"], 2.0) and "panel_code" not in self.found:
            prompt = "E — осмотреть панель"
        elif self._near(self.world.points["monitors"], 2.5) and "monitor_record" not in self.found:
            prompt = "E — просмотреть запись CAM 05"
        elif self._near(self.world.points["lever"], 2.0) and "lever_trace" not in self.found:
            prompt = "E — осмотреть рычаг"
        elif self._near(self.world.points["lever"], 2.0) and "field_disabled" not in self.found:
            prompt = "E — отключить поле"
        elif self._near(self.world.points["terminal"], 2.2) and self.chapter == 6:
            prompt = "E — открыть терминал"
        self.story.set_prompt(prompt)

    def interact(self):
        if not self.game_started or self.paused:
            return
        if self._near(self.world.points["clue"], 2.0) and "footprints" not in self.found:
            self.found.add("footprints")
            self.story.add_clue("footprints", "Следы босых ног ведут от камеры A3 к душевой.")
            self.world.clue.enabled = False
            self.objective = "Проверить панель управления в душевой."
        elif self._near(self.world.points["panel"], 2.0) and "panel_code" not in self.found:
            self.found.add("panel_code")
            self.story.add_clue("panel_code", "На щитке процарапан код 05-17 и слово SOURCE.")
            self.world.lock.color = color.rgb32(70, 220, 150)
            self.objective = "Войти в комнату наблюдения."
        elif self._near(self.world.points["monitors"], 2.5) and "monitor_record" not in self.found:
            self.found.add("monitor_record")
            self.story.add_clue("monitor_record", "На CAM 05 силуэт стоит за оператором, которого нет в комнате.")
            self.world.show_ghost_on_monitors()
            self.objective = "Исследовать технический коридор."
            self._trigger_anomaly()
        elif self._near(self.world.points["lever"], 2.0) and "lever_trace" not in self.found:
            self.found.add("lever_trace")
            self.story.add_clue("lever_trace", "На рукояти рычага свежая влага и отпечаток ладони.")
            self.objective = "Потянуть рычаг и отключить силовое поле."
        elif self._near(self.world.points["lever"], 2.0) and "field_disabled" not in self.found:
            self.world.disable_field()
            self.found.add("field_disabled")
            self.story.add_clue("field_disabled", "Силовое поле отключено. Контур открыт.")
            self.objective = "Добраться до финального терминала."
        elif self._near(self.world.points["terminal"], 2.2) and self.chapter == 6:
            self._terminal_choice()

    def _terminal_choice(self):
        self.paused = True
        mouse.locked = False
        self.story._make_panel("TERMINAL / SOURCE",
            "Доступны два протокола.\n\n1 — передать данные Аллану и открыть шлюз.\n"
            "2 — стереть запись и остаться внутри объекта.",
            [("1 — ЭВАКУАЦИЯ", lambda: self._finish(True)),
             ("2 — ОСТАТЬСЯ", lambda: self._finish(False))])

    def _finish(self, rescued):
        self.story.show_ending(rescued)
        self.paused = True
        mouse.locked = False

    def _trigger_anomaly(self):
        if self.anomaly_active:
            return
        self.anomaly_active = True
        self.enemy.enabled = True
        self.enemy.position = (0, 0, 29)
        self.story.source_log("WARNING: CAM 05 entity mismatch.")
        self.world.flicker(self.elapsed, scare=True)
        invoke(self._vanish_anomaly, delay=4.5)

    def _vanish_anomaly(self):
        if self.enemy:
            self.enemy.enabled = False
        self.anomaly_active = False
        if self.story:
            self.story.source_log("CAM 05: frame corruption recovered.")

    def _call_allan(self):
        if not self.story.dialogue_open:
            self.story.open_call(self._call_choice)
            self._play("call_beep")

    def _call_choice(self, choice):
        self.call_choice = choice
        self._play("call_static")

    def _toggle_flashlight(self):
        if self.battery <= 0:
            self.flash_on = False
        else:
            self.flash_on = not self.flash_on
        self.world.set_flashlight(self.flash_on)
        self.flash_label.text = "F  ФОНАРЬ: " + ("ВКЛ" if self.flash_on else "ВЫКЛ")
        self._play("flashlight")

    def _fire(self):
        if self.weapon_index == 1:
            self._play("crowbar")
            self.weapon_root.rotation_x = -12
            invoke(setattr, self.weapon_root, "rotation_x", 0, delay=.16)
            return
        if self.weapon_index == 2:
            if self.ammo[2] == "0 / 48" or self.reloading:
                return
            current = int(self.ammo[2].split(" / ")[0]) - 1
            self.ammo[2] = f"{current} / 48"
            self._play("pistol")
        else:
            if self.ammo[3] == "0 / 24" or self.reloading:
                return
            current = int(self.ammo[3].split(" / ")[0]) - 1
            self.ammo[3] = f"{current} / 24"
            self._play("shotgun")

    def _reload(self):
        if self.weapon_index not in (2, 3) or self.reloading:
            return
        self.reloading = True
        weapon = self.weapon_index
        invoke(self._finish_reload, weapon, delay=1.6 if weapon == 2 else 2.4)

    def _finish_reload(self, weapon):
        self.ammo[weapon] = "12 / 48" if weapon == 2 else "6 / 24"
        self.reloading = False
        if self.story:
            self.story.source_log(f"WEAPON {weapon}: reload complete.")

    def input(self, key):
        if not self.game_started:
            if key == "escape":
                application.quit()
            return
        if key in ("1", "2", "3") and self.story.dialogue_open:
            # Цифровые реплики звонка Аллану; выбор учитывает уже собранные улики.
            choice = int(key)
            self._call_choice(choice)
            self.story._make_panel("ЗВОНОК: АЛЛАН",
                f"Реплика {choice} передана. {('Следы A3' if choice == 1 else 'Запись CAM 05' if choice == 2 else 'Силовое поле')} учтены в разговоре.",
                [("Завершить звонок", self.story._close_panel)])
            return
        if key == "escape":
            if self.story.dialogue_open or self.story.console_open:
                self.story._close_panel()
                self.paused = False
                mouse.locked = True
            else:
                self.paused = not self.paused
                mouse.locked = not self.paused
                if self.paused:
                    self.story._make_panel("ПАУЗА",
                        "Esc — вернуться в игру. F1 — журнал SOURCE.",
                        [("Продолжить", self._resume)])
                else:
                    self.story._close_panel()
            return
        if self.paused:
            return
        if key == "e":
            self.interact()
        elif key == "f":
            self._toggle_flashlight()
        elif key == "c":
            self._call_allan()
        elif key == "1":
            self.select_weapon(1)
        elif key == "2":
            self.select_weapon(2)
        elif key == "3":
            self.select_weapon(3)
        elif key == "r":
            self._reload()
        elif key == "left mouse down":
            self._fire()
        elif key == "f1":
            self.story.open_console()

    def _resume(self):
        self.story._close_panel()
        self.paused = False
        mouse.locked = True

    def update(self):
        try:
            if not self.game_started:
                if self.lobby:
                    self.lobby.update()
                return
            if self.paused:
                return
            self.elapsed += time.dt
            self._move_player()
            self._stage_update()
            self._interactions()
            self.world.flicker(self.elapsed, self.anomaly_active)
            if self.flash_on:
                self.battery = max(0, self.battery - 2.8 * time.dt)
                if self.battery <= 0:
                    self.flash_on = False
                    self.world.set_flashlight(False)
                    self.flash_label.text = "F  ФОНАРЬ: РАЗРЯЖЕН"
            else:
                self.battery = min(100, self.battery + .65 * time.dt)
            self.health = max(0, self.health - (0.25 * time.dt if self.anomaly_active else 0))
            if self.health <= 0:
                self.story.source_log("HEV: vital signs critical.")
                self._finish(False)
            if self.enemy and self.enemy.enabled and self._distance(self.enemy.position) < 2.0:
                self.health = max(0, self.health - 12 * time.dt)
            ammo = self.ammo[self.weapon_index]
            self.story.set_hud(self.chapter, self.objective, self.health,
                self.energy, self.battery, ammo, self.weapon_names[self.weapon_index])
        except Exception:
            log_error(traceback.format_exc())
            raise

    def destroy(self):
        try:
            if self.story:
                self.story.destroy()
            if self.world:
                self.world.destroy()
        except Exception:
            log_error(traceback.format_exc())


_game = None


def update():
    if _game:
        _game.update()


def input(key):
    if _game:
        _game.input(key)


def main():
    global _game
    try:
        _game = NovaGame()
    except Exception:
        log_error(traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
