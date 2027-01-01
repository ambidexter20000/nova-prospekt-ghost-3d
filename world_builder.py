"""3D-мир «Призрака Нова Проспект»: геометрия, свет, двери, коллизии."""
import math
import random

from panda3d.core import AmbientLight, Material, PerspectiveLens, PointLight, Spotlight
from ursina import Entity, Mesh, Vec3, camera, color, destroy, scene

import assets_gen


class Geo:
    """Собирает много деталей в один меш, чтобы не плодить draw call."""

    def __init__(self):
        self.v, self.t, self.uv, self.n = [], [], [], []

    def quad(self, points, normal, uvs):
        k = len(self.v)
        self.v += [Vec3(*p) for p in points]
        self.n += [Vec3(*normal)] * 4
        self.uv += uvs
        self.t += [k, k + 1, k + 2, k, k + 2, k + 3]

    def box(self, x, y, z, w, h, d):
        center, half = (x, y, z), (w / 2, h / 2, d / 2)
        for axis in range(3):
            a, b = (2, 1) if axis == 0 else (0, 2) if axis == 1 else (0, 1)
            for sign in (-1, 1):
                points, uvs = [], []
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = list(center)
                    p[axis] += sign * half[axis]
                    p[a] += i * half[a]
                    p[b] += j * half[b]
                    points.append(p)
                    uvs.append((p[a] / 3, p[b] / 3))
                normal = [0, 0, 0]
                normal[axis] = sign
                self.quad(points, normal, uvs)
        return self

    def cyl(self, x, y, z, radius, length, axis=1, sides=10):
        a, b = [i for i in range(3) if i != axis]
        for s in range(sides):
            points, uvs, normals = [], [], []
            for step, end in ((s, -1), (s + 1, -1), (s + 1, 1), (s, 1)):
                angle = math.tau * step / sides
                p, normal = [x, y, z], [0, 0, 0]
                normal[a], normal[b] = math.cos(angle), math.sin(angle)
                p[a] += normal[a] * radius
                p[b] += normal[b] * radius
                p[axis] += end * length / 2
                points.append(p)
                normals.append(Vec3(*normal))
                uvs.append((step / sides, end * length / 6))
            self.quad(points, (0, 0, 0), uvs)
            self.n[-4:] = normals
        return self

    def mesh(self):
        return Mesh(vertices=self.v, triangles=self.t, uvs=self.uv, normals=self.n)


class World:
    def __init__(self, tex_size=512):
        self.root = Entity()
        self.solids, self.textured, self.glossy, self.puddles = [], [], [], []
        self.lamps, self.shadow_lights, self.light_nodes = [], [], []
        self.monitors, self.crates, self.doors = [], [], {}
        self.tex_size = tex_size
        scene.setShaderAuto()
        self.build_shell()
        self.build_a3()
        self.build_shower()
        self.build_watch_room()
        self.build_tech()
        self.build_lights()
        # точки взаимодействия и целей для сюжета
        self.points = {"clue": Vec3(-3, .3, 12), "reflection": Vec3(-1, 0, 27),
                       "panel": Vec3(-5.6, 1.4, 35), "monitors": Vec3(4.8, 1.55, 46),
                       "lever": Vec3(5.7, 1.4, 62), "terminal": Vec3(0, 1.4, 75.6)}

    # ---------- базовые средства ----------
    def add(self, geo, tex=None, tint=color.white, gloss=False, parent=None, lit=True):
        e = Entity(parent=parent or self.root, model=geo.mesh(), color=tint, double_sided=True)
        e.shader = None
        if tex:
            e.texture = assets_gen.texture(tex, self.tex_size)
            self.textured.append((e, tex))
        if gloss:
            self.glossy.append(e)
        if not lit:
            e.setLightOff()
        return e

    def block(self, x, z, w, d):
        rect = (x - w / 2, x + w / 2, z - d / 2, z + d / 2)
        self.solids.append(rect)
        return rect

    def wall(self, geo, x, z, w, d, h=4.5):
        geo.box(x, h / 2, z, w, h, d)
        self.block(x, z, w, d)

    def free(self, x, z, radius=.3):
        return not any(a - radius < x < b + radius and c - radius < z < e + radius
                       for a, b, c, e in self.solids)

    # ---------- коробка уровня ----------
    def build_shell(self):
        floor, tiles, ceiling, walls, trim = Geo(), Geo(), Geo(), Geo(), Geo()
        floor.box(0, -.1, 11, 12, .2, 26).box(0, -.1, 61, 12, .2, 34)
        tiles.box(0, -.1, 32, 12, .2, 16)
        ceiling.box(0, 4.6, 38, 12.4, .2, 80.4)
        for side in (-1, 1):
            self.wall(walls, side * 6.2, 38, .4, 80)
            trim.box(side * 5.96, .15, 38, .08, .3, 80)
        self.wall(walls, 0, -2.2, 12, .4)
        self.wall(walls, 0, 78.2, 12, .4)
        for z in range(0, 78, 8):
            ceiling.box(0, 4.35, z, 12, .3, .45)
            for side in (-1, 1):
                trim.box(side * 5.85, 2.25, z, .3, 4.5, .45)
        self.add(floor, "wet_floor", gloss=True)
        self.add(tiles, "tile", gloss=True)
        self.add(ceiling, "concrete")
        self.add(walls, "concrete")
        self.add(trim, "metal")
        for name, z in (("a3", 24), ("watch", 40), ("tech", 52), ("final", 70)):
            part, frame = Geo(), Geo()
            for x in (-3.75, 3.75):
                self.wall(part, x, z, 4.5, .4)
            part.box(0, 3.75, z, 3, 1.5, .4)
            for x in (-1.55, 1.55):
                frame.box(x, 1.5, z, .14, 3, .55)
            frame.box(0, 3.05, z, 3.25, .14, .55)
            self.add(part, "tile" if name == "a3" else "concrete")
            self.add(frame, "metal")
            if name in ("watch", "tech"):
                leaf = Geo().box(0, 1.5, z, 2.96, 3, .18)
                for y in (.4, 1.5, 2.6):
                    leaf.box(0, y, z - .12, 2.8, .12, .08)
                self.doors[name] = (self.add(leaf, "metal"), self.block(0, z, 3, .25))

    # ---------- сектор A3 ----------
    def build_a3(self):
        iron, frames, cloth, cells = Geo(), Geo(), Geo(), Geo()
        for side in (-1, 1):
            for i in range(41):
                iron.cyl(side * 3.5, 2.2, 2 + i * .5, .035, 4.4, sides=6)
            for y in (.12, 1.1, 2.25, 3.4, 4.3):
                iron.box(side * 3.5, y, 12, .11, .1, 20)
            self.block(side * 3.5, 12, .2, 20.2)
            cells.box(side * 4.75, 2.25, 12, 2.5, .16, 20)
            for z in (2, 7, 12, 17, 22):
                self.wall(cells, side * 4.75, z, 2.5, .2)
            for z in (4.5, 9.5, 14.5, 19.5):
                for y in (.55, 2.9):
                    frames.box(side * 5.35, y, z, 1.1, .1, 2.4)
                    cloth.box(side * 5.35, y + .13, z, 1, .16, 2.2)
                    cloth.box(side * 5.35, y + .27, z + .8, .75, .14, .45)
                for lz in (z - 1.15, z + 1.15):
                    frames.cyl(side * 4.85, 1.75, lz, .045, 3.5)
                for y in (.9, 1.3, 1.7, 2.1, 2.5):
                    frames.box(side * 4.82, y, z - .9, .06, .05, .5)
        self.add(iron, "bars")
        self.add(cells, "concrete")
        self.add(frames, "metal")
        self.add(cloth, tint=color.rgb32(105, 105, 82))
        prints = Geo()
        for i in range(5):
            prints.box(-2.2 - i * .24, .015, 10.6 + i * .34, .15, .008, .32)
        self.clue = self.add(prints, tint=color.rgb32(12, 14, 12))
        self.ghost = self.figure(-4.4, 12)

    # ---------- душевая ----------
    def build_shower(self):
        pipes, stalls, drains = Geo(), Geo(), Geo()
        for y in (2.75, 3.15):
            pipes.cyl(-5.75, y, 32, .09, 15, axis=2)
        for z in (27, 30, 33, 37):
            pipes.cyl(-5.75, 1.95, z, .05, 1.6).cyl(-5.45, 2.75, z, .04, .6, axis=0)
            pipes.cyl(-5.15, 2.65, z, .15, .12)
            drains.cyl(-4.2, .01, z, .22, .02, sides=14)
        for z in (27.5, 31, 34.5, 38):
            self.wall(stalls, 4.4, z, 3.2, .18, 2.4)
            pipes.cyl(2.85, 2.48, z, .05, .16)
        self.add(pipes, "bars")
        self.add(stalls, "tile")
        self.add(drains, "metal")
        rnd = random.Random(5)
        for x, z, r in ((-1, 27, 1.3), (1, 31, .9), (-2.5, 36, 1.1), (0, 14, .8), (1, 58, 1)):
            water = Geo()
            rim = [(x + math.cos(i * math.tau / 16) * r * rnd.uniform(.65, 1.2), .012,
                    z + math.sin(i * math.tau / 16) * r * rnd.uniform(.5, .9)) for i in range(16)]
            for i in range(16):
                water.quad([(x, .012, z), rim[i], rim[(i + 1) % 16], (x, .012, z)], (0, 1, 0), [(0, 0)] * 4)
            puddle = self.add(water, tint=color.rgba32(30, 62, 75, 150), gloss=True)
            puddle.setTransparency(True)
            self.puddles.append(puddle)
        self.panel = self.add(Geo().box(-5.82, 1.4, 35, .3, 1.2, .9).box(-5.65, 1.4, 35, .04, 1.05, .75), "metal")
        self.lock = self.add(Geo().box(-5.56, 1.15, 35, .12, .2, .22).cyl(-5.56, 1.32, 34.93, .022, .18)
                             .cyl(-5.56, 1.32, 35.07, .022, .18).cyl(-5.56, 1.41, 35, .022, .16, axis=2),
                             tint=color.rgb32(190, 150, 55))
        self.crate(-4.3, 29)

    # ---------- комната слежения ----------
    def build_watch_room(self):
        desk, casing, keys, chair = Geo(), Geo(), Geo(), Geo()
        desk.box(4.7, .9, 46, 1.5, .14, 6.2)
        for z in (43.1, 46, 48.9):
            desk.box(4.9, .43, z, 1.1, .86, .16)
        self.block(4.7, 46, 1.5, 6.2)
        for z in (44, 46, 48):
            casing.box(5.3, 1.55, z, .65, 1, 1.45).box(5.2, 1, z, .4, .1, .5)
            screen = Geo()
            screen.quad([(4.96, 1.17, z + .6), (4.96, 1.17, z - .6), (4.96, 1.93, z - .6), (4.96, 1.93, z + .6)],
                        (-1, 0, 0), [(0, 0), (1, 0), (1, 1), (0, 1)])
            self.monitors.append(self.add(screen, "crt", lit=False))
            for row in range(3):
                for col in range(7):
                    keys.box(4.15 + row * .13, .99, z - .36 + col * .12, .09, .04, .09)
        chair.box(2.9, .55, 46, .7, .1, .7).box(2.55, 1.05, 46, .1, .9, .7).cyl(2.9, .28, 46, .07, .5)
        chair.box(2.9, .05, 46, .8, .08, .12).box(2.9, .05, 46, .12, .08, .8)
        self.block(2.85, 46, .8, .7)
        for z in (42, 43.2, 49.4, 50.6):
            self.wall(desk, -5.35, z, 1, 1.1, 2.7)
            for y in (.6, 1.3, 2):
                keys.box(-4.82, y, z, .04, .06, .6)
        self.add(desk, "metal")
        self.add(casing, "concrete", color.rgb32(150, 150, 125))
        self.add(keys, tint=color.rgb32(25, 28, 30))
        self.add(chair, "bars")

    # ---------- технический коридор и финал ----------
    def build_tech(self):
        pipes, boxes, console = Geo(), Geo(), Geo()
        for side in (-1, 1):
            for y in (3.4, 3.75, 4.05):
                pipes.cyl(side * 5.6, y, 61, .1, 17.6, axis=2)
            for z in (55, 59, 67):
                self.wall(boxes, side * 5.45, z, 1, 1.4, 1.8)
            boxes.box(side * 5.7, 2.25, 64, .6, 4.5, .6)
        boxes.box(5.88, 1.4, 62, .2, 1.1, .7)
        self.add(pipes, "bars")
        self.add(boxes, "metal")
        self.lever = Entity(parent=self.root, position=(5.72, 1.4, 62))
        self.add(Geo().cyl(0, .22, 0, .045, .5), "metal", parent=self.lever)
        self.add(Geo().box(0, .5, 0, .14, .14, .3), tint=color.red, parent=self.lever)
        beams = Geo()
        for i in range(12):
            beams.box(0, .25 + i * .37, 64, 11, .035, .03)
        self.field = self.add(beams, tint=color.rgb32(70, 195, 255), lit=False)
        glow = self.add(Geo().box(0, 2.25, 64, 11, 4.5, .02), tint=color.rgba32(60, 170, 255, 55),
                        parent=self.field, lit=False)
        glow.setTransparency(True)
        self.field_rect = self.block(0, 64, 12, .2)
        console.box(0, .5, 76, 2.6, 1, .9).box(0, 1.08, 75.8, 2.4, .14, .7).box(0, 1.75, 76.25, 1.7, 1.15, .3)
        self.block(0, 76, 2.6, .9)
        self.add(console, "metal")
        final = Geo()
        final.quad([(-.75, 1.25, 76.08), (.75, 1.25, 76.08), (.75, 2.25, 76.08), (-.75, 2.25, 76.08)],
                   (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)])
        self.add(final, "crt", lit=False)
        self.crate(3.6, 57)
        self.crate(2.8, 21)

    def crate(self, x, z):
        body = Geo().box(0, .5, 0, .9, .9, .9)
        edges = Geo()
        for a in (-.45, .45):
            for b in (-.45, .45):
                edges.box(a, .5, b, .1, 1, .1).box(a, .5 + b, 0, .1, .1, 1).box(0, .5 + b, a, 1, .1, .1)
        crate = self.add(body, "bars")
        crate.position = (x, 0, z)
        self.add(edges, "metal", parent=crate)
        self.crates.append(crate)

    def figure(self, x, z):
        geo = Geo().cyl(0, 1.15, 0, .24, .85).cyl(0, 1.72, 0, .17, .3).cyl(0, 1.57, 0, .07, .1)
        for side in (-1, 1):
            geo.cyl(side * .13, .37, 0, .095, .74).cyl(side * .33, 1.1, 0, .065, .85)
        ghost = self.add(geo, tint=color.rgba32(6, 16, 16, 185), lit=False)
        ghost.position = (x, 0, z)
        ghost.setTransparency(True)
        return ghost

    # ---------- свет ----------
    def light(self, light, pos=(0, 0, 0), parent=None):
        node = (parent or self.root).attachNewNode(light)
        node.setPos(*pos)
        scene.setLight(node)
        self.light_nodes.append(node)
        return node

    def spot(self, fov, rgb):
        s = Spotlight("spot")
        lens = PerspectiveLens()
        lens.setFov(fov)
        lens.setNearFar(.2, 30)
        s.setLens(lens)
        s.setColor((*rgb, 1))
        return s

    def build_lights(self):
        ambient = AmbientLight("ambient")
        ambient.setColor((.17, .23, .25, 1))
        self.light(ambient)
        housings = Geo()
        for z in (6, 18, 32, 46, 60, 74):
            lamp = PointLight("lamp")
            lamp.setAttenuation((1, 0, .07))
            self.light(lamp, (0, 3.8, z))
            self.lamps.append(lamp)
            housings.box(0, 4.35, z, 1.8, .12, .5)
            self.add(Geo().cyl(0, 4.25, z, .07, 1.5, axis=0), tint=color.rgb32(200, 245, 235), lit=False)
        self.add(housings, "metal")
        for z in (12, 58):
            s = self.spot(110, (.5, .65, .65))
            node = self.light(s, (0, 4.15, z))
            node.lookAt(0, 0, z + .1)
            self.shadow_lights.append(s)
        self.flash = self.spot(48, (2.4, 2.3, 2))
        self.flash.setAttenuation((1, 0, .012))
        self.flash_node = camera.attachNewNode(self.flash)
        self.flash_on = False

    def set_flashlight(self, on):
        self.flash_on = on
        scene.setLight(self.flash_node) if on else scene.clearLight(self.flash_node)

    def flicker(self, t, scare=False):
        for i, lamp in enumerate(self.lamps):
            dim = math.sin(t * 7 + i * 9) > .97 or (scare and random.random() < .5)
            k = .2 if dim else 1
            lamp.setColor((.65 * k, .9 * k, .85 * k, 1))

    # ---------- настройки и события ----------
    def set_quality(self, level):
        """0 — низкое, 1 — среднее, 2 — высокое."""
        self.tex_size = (128, 256, 512)[level]
        res = (512, 1024, 2048)[level]
        for e, name in self.textured:
            e.texture = assets_gen.texture(name, self.tex_size)
        for s in self.shadow_lights:
            s.setShadowCaster(level > 0, res, res)
        self.flash.setShadowCaster(True, res, res)
        scene.fog_color = color.rgb32(12, 28, 30)
        scene.fog_density = (.055, .038, .026)[level]

    def set_wet(self, wet):
        for e in self.glossy:
            m = Material()
            v = .9 if wet else 0
            m.setSpecular((v, v, v, 1))
            m.setShininess(80 if wet else 1)
            e.setMaterial(m, 1)
        for p in self.puddles:
            p.enabled = wet

    def show_ghost_on_monitors(self):
        for m in self.monitors:
            m.texture = assets_gen.texture("crt_ghost", self.tex_size)
            self.textured = [(e, "crt_ghost" if e == m else n) for e, n in self.textured]

    def open_door(self, name):
        leaf, rect = self.doors[name]
        leaf.animate_y(3.1, duration=1.2)
        if rect in self.solids:
            self.solids.remove(rect)

    def disable_field(self):
        self.field.enabled = False
        self.lever.animate_rotation_x(70, duration=.4)
        if self.field_rect in self.solids:
            self.solids.remove(self.field_rect)

    def destroy(self):
        for node in self.light_nodes + [self.flash_node]:
            scene.clearLight(node)
            node.removeNode()
        destroy(self.root)
