"""Modelo exterior del AOC 24G42E para el Expositor.

Uso (sin interfaz):
  blender -b --factory-startup --python tools/blender/monitor_24g42e.py -- models/monitor.glb [carpeta_renders]

Coordenadas: se trabaja en las de la página (three.js, Y arriba, el frente mira a +Z,
1 unidad = 100 mm, centro de la pantalla en el origen) y se convierten a Blender
(Z arriba, el frente mira a -Y). El exportador glTF las devuelve a Y arriba.

Medidas sacadas de las fotos de referencia (vista trasera de 800 px: el marco ocupa
765 px de ancho = 5,42 unidades, unos 141 px por unidad).
"""
import math
import os
import sys

import bmesh
import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SALIDA = os.path.abspath(ARGS[0] if ARGS else "monitor.glb")
RENDERS = os.path.abspath(ARGS[1]) if len(ARGS) > 1 else None

W, H = 5.28, 2.97          # pantalla 23,8"
PX = 141.0                 # px por unidad en la foto trasera
CX_PX, TOP_PX, TOP_Y = 397.0, 88.0, 1.555


def B(x, y, z):
    """three.js -> Blender."""
    return (x, -z, y)


def trasera(px, py):
    """Punto de la foto trasera -> (x, y) de la página. Desde atrás la izquierda es +x."""
    return (-(px - CX_PX) / PX, TOP_Y - (py - TOP_PX) / PX)


def rrect(w, h, r, cx=0.0, cy=0.0, seg=6):
    pts = []
    esquinas = [(cx + w / 2 - r, cy + h / 2 - r, 0), (cx - w / 2 + r, cy + h / 2 - r, 90),
                (cx - w / 2 + r, cy - h / 2 + r, 180), (cx + w / 2 - r, cy - h / 2 + r, 270)]
    for ex, ey, a0 in esquinas:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((ex + r * math.cos(a), ey + r * math.sin(a)))
    return pts


# ---------------------------------------------------------------- escena

bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene


def material(nombre, color, rough=0.5, metal=0.0, emision=None):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emision:
        p.inputs["Emission Color"].default_value = (*emision, 1)
        p.inputs["Emission Strength"].default_value = 2.0
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


MAT = {
    "Plastico": material("Plastico", srgb("#111114"), 0.62),
    "Bisel": material("Bisel", srgb("#0b0b0d"), 0.35),
    "Acento": material("Acento", srgb("#c8102e"), 0.4, 0.0, srgb("#c8102e")),
    "Logo": material("Logo", srgb("#c4c6cc"), 0.3, 0.7),
    "Hueco": material("Hueco", srgb("#040405"), 0.85),
    "Metal": material("Metal", srgb("#a3a8b0"), 0.25, 0.9),
    "Soporte": material("Soporte", srgb("#141417"), 0.45, 0.1),
    "LED": material("LED", srgb("#ffffff"), 0.2, 0.0, srgb("#ffffff")),
    "Etiqueta": material("Etiqueta", srgb("#050506"), 0.15),
}

PARTES = {}


def parte(nombre):
    if nombre not in PARTES:
        e = bpy.data.objects.new(nombre, None)
        escena.collection.objects.link(e)
        PARTES[nombre] = e
    return PARTES[nombre]


def objeto(nombre, bm, mat, padre, bisel=0.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = False
    me.materials.append(MAT[mat])
    ob = bpy.data.objects.new(nombre, me)
    escena.collection.objects.link(ob)
    ob.parent = parte(padre)
    if bisel:
        mod = ob.modifiers.new("Bisel", "BEVEL")
        mod.width = bisel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(35)
        ob.modifiers.new("Normales", "WEIGHTED_NORMAL").keep_sharp = True
    return ob


def anillo_caras(bm, a, b, cerrar=True):
    n = len(a)
    for i in range(n if cerrar else n - 1):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))


def loft(nombre, poly_a, za, poly_b, zb, mat, padre, bisel=0.0):
    """Une dos polígonos (mismo número de vértices) a dos profundidades y pone tapas."""
    bm = bmesh.new()
    va = [bm.verts.new(B(x, y, za)) for x, y in poly_a]
    vb = [bm.verts.new(B(x, y, zb)) for x, y in poly_b]
    anillo_caras(bm, va, vb)
    bm.faces.new(va)
    bm.faces.new(list(reversed(vb)))
    return objeto(nombre, bm, mat, padre, bisel)


def prisma(nombre, poly, z0, z1, mat, padre, bisel=0.0):
    return loft(nombre, poly, z0, poly, z1, mat, padre, bisel)


def marco_con_hueco(nombre, exterior, interior, z0, z1, mat, padre, bisel=0.0):
    bm = bmesh.new()
    e0 = [bm.verts.new(B(x, y, z0)) for x, y in exterior]
    e1 = [bm.verts.new(B(x, y, z1)) for x, y in exterior]
    i0 = [bm.verts.new(B(x, y, z0)) for x, y in interior]
    i1 = [bm.verts.new(B(x, y, z1)) for x, y in interior]
    anillo_caras(bm, e0, e1)
    anillo_caras(bm, i1, i0)
    anillo_caras(bm, e1, i1)     # frente
    anillo_caras(bm, i0, e0)     # trasera del aro
    return objeto(nombre, bm, mat, padre, bisel)


def caja(nombre, cx, cy, cz, sx, sy, sz, mat, padre, bisel=0.0):
    poly = [(cx - sx / 2, cy - sy / 2), (cx + sx / 2, cy - sy / 2), (cx + sx / 2, cy + sy / 2), (cx - sx / 2, cy + sy / 2)]
    return prisma(nombre, poly, cz + sz / 2, cz - sz / 2, mat, padre, bisel)


def disco(nombre, cx, cy, z0, z1, r_ext, r_int, mat, padre, seg=96):
    ext = [(cx + r_ext * math.cos(2 * math.pi * i / seg), cy + r_ext * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    if r_int <= 0:
        return prisma(nombre, ext, z0, z1, mat, padre)
    inn = [(cx + r_int * math.cos(2 * math.pi * i / seg), cy + r_int * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    return marco_con_hueco(nombre, ext, inn, z0, z1, mat, padre)


def texto(nombre, cuerpo, tam, x, y, z, mat, padre, detras=False, espaciado=1.0, grosor=0.006, cursiva=0.0):
    cu = bpy.data.curves.new(nombre, "FONT")
    cu.body = cuerpo
    cu.size = tam
    cu.extrude = grosor
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_character = espaciado
    cu.shear = cursiva
    tmp = bpy.data.objects.new(nombre + "_tmp", cu)
    escena.collection.objects.link(tmp)
    tmp.location = B(x, y, z)
    tmp.rotation_euler = (math.radians(90), 0, math.radians(180) if detras else 0)
    bpy.context.view_layer.update()
    ev = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = bpy.data.meshes.new_from_object(ev)
    me.transform(tmp.matrix_world)
    bpy.data.objects.remove(tmp)
    me.materials.clear()
    me.materials.append(MAT[mat])
    ob = bpy.data.objects.new(nombre, me)
    escena.collection.objects.link(ob)
    ob.parent = parte(padre)
    return ob


# ---------------------------------------------------------------- marco frontal
# Biseles finos en tres lados y barbilla de 0,2 abajo. El aro llega hasta z = -0,05 y tapa
# por los lados las capas internas cuando el monitor está cerrado.

EXT = rrect(W + 0.14, H + 0.27, 0.05, 0, -0.065)
INT = rrect(W, H, 0.012, 0, 0)
marco_con_hueco("MarcoAro", EXT, INT, 0.075, -0.05, "Bisel", "Marco", bisel=0.008)
texto("LogoFrontal", "AOC", 0.085, 0, -H / 2 - 0.1, 0.0765, "Logo", "Marco", grosor=0.002, cursiva=0.18)
# botones OSD bajo la barbilla, a la derecha vista de frente, y el LED de encendido
for i in range(5):
    caja(f"Boton{i}", 1.45 + i * 0.16, -H / 2 - 0.205, 0.0, 0.1, 0.02, 0.05, "Plastico", "Marco")
caja("LED", 2.42, -H / 2 - 0.205, 0.045, 0.03, 0.012, 0.012, "LED", "Marco")


# ---------------------------------------------------------------- carcasa trasera
# Placa fina del tamaño del marco + volumen facetado en forma de gema, una meseta superior
# con el aro rojo y el logo, y una franja inferior con la etiqueta y la toma del soporte.

# el canto se estrecha hacia atrás, como en el perfil real (50,6 mm de grosor total sin soporte)
PLACA_ATRAS = rrect(W + 0.02, H + 0.15, 0.05, 0, -0.065)
loft("Placa", EXT, -0.05, PLACA_ATRAS, -0.13, "Plastico", "Carcasa", bisel=0.012)

def poly_px(pts):
    return [trasera(px, py) for px, py in pts]

BASE_GEMA = poly_px([(95, 150), (700, 150), (765, 300), (740, 525), (55, 525), (30, 300)])
TOPE_GEMA = poly_px([(135, 175), (660, 175), (712, 300), (690, 508), (105, 508), (83, 300)])
loft("Gema", BASE_GEMA, -0.13, TOPE_GEMA, -0.34, "Plastico", "Carcasa", bisel=0.014)

MESETA_A = poly_px([(150, 182), (645, 182), (692, 300), (678, 398), (118, 398), (103, 300)])
MESETA_B = poly_px([(190, 202), (606, 202), (650, 300), (640, 388), (156, 388), (144, 300)])
loft("Meseta", MESETA_A, -0.34, MESETA_B, -0.43, "Plastico", "Carcasa", bisel=0.012)

ANILLO_C = trasera(393, 290)
disco("AroRojo", ANILLO_C[0], ANILLO_C[1], -0.428, -0.438, 0.86, 0.81, "Acento", "Carcasa")
# zona VESA dentro del aro, un pelo más hundida
disco("ZonaVesa", ANILLO_C[0], ANILLO_C[1], -0.425, -0.432, 0.80, 0, "Plastico", "Carcasa")

lx, ly = trasera(580, 292)
texto("LogoAOC", "AOC", 0.2, lx, ly, -0.433, "Logo", "Carcasa", detras=True, grosor=0.004, cursiva=0.18)
gx, gy = trasera(580, 318)
texto("LogoGaming", "GAMING", 0.075, gx, gy, -0.433, "Logo", "Carcasa", detras=True, grosor=0.003, espaciado=1.35)

# franja inferior: etiqueta brillante, toma del soporte y ranura Kensington
ex0, ey0 = trasera(635, 452)
ex1, ey1 = trasera(462, 520)
caja("Etiqueta", (ex0 + ex1) / 2, (ey0 + ey1) / 2, -0.342, abs(ex1 - ex0), abs(ey1 - ey0), 0.006, "Etiqueta", "Carcasa")
tx0, ty0 = trasera(445, 425)
tx1, ty1 = trasera(350, 505)
caja("TomaSoporte", (tx0 + tx1) / 2, (ty0 + ty1) / 2, -0.338, abs(tx1 - tx0), abs(ty1 - ty0), 0.01, "Hueco", "Carcasa")
kx, ky = trasera(700, 470)
caja("Kensington", kx, ky, -0.34, 0.05, 0.09, 0.012, "Hueco", "Carcasa")

# conectores en la cara inferior: hueco oscuro con HDMI, DisplayPort y jack mirando abajo
PY_BAJO = trasera(0, 523)[1]
caja("HuecoPuertos", 0.98, PY_BAJO, -0.27, 0.95, 0.03, 0.17, "Hueco", "Carcasa")
caja("PuertoHDMI", 1.22, PY_BAJO - 0.012, -0.27, 0.16, 0.015, 0.06, "Metal", "Carcasa")
caja("PuertoDP", 0.94, PY_BAJO - 0.012, -0.27, 0.16, 0.015, 0.06, "Metal", "Carcasa")
caja("PuertoJack", 0.7, PY_BAJO - 0.012, -0.27, 0.06, 0.015, 0.06, "Metal", "Carcasa")


# ---------------------------------------------------------------- soporte
# Columna rectangular algo más ancha abajo y base hexagonal alargada con el canto biselado.

NZ = -0.49
def chaflan(ax, az, c):
    """Rectángulo de semilados ax, az con las esquinas achaflanadas c (8 vértices)."""
    return [(-ax + c, NZ - az), (ax - c, NZ - az), (ax, NZ - az + c), (ax, NZ + az - c),
            (ax - c, NZ + az), (-ax + c, NZ + az), (-ax, NZ + az - c), (-ax, NZ - az + c)]


cuello_arriba = chaflan(0.2, 0.09, 0.035)
cuello_abajo = chaflan(0.25, 0.12, 0.045)


def loft_vertical(nombre, poly_a, ya, poly_b, yb, mat, padre, bisel=0.0):
    """Como loft pero con polígonos en el plano XZ de la página y alturas en Y."""
    bm = bmesh.new()
    va = [bm.verts.new(B(x, ya, z)) for x, z in poly_a]
    vb = [bm.verts.new(B(x, yb, z)) for x, z in poly_b]
    anillo_caras(bm, va, vb)
    bm.faces.new(va)
    bm.faces.new(list(reversed(vb)))
    return objeto(nombre, bm, mat, padre, bisel)


loft_vertical("Cuello", cuello_arriba, -0.9, cuello_abajo, -2.6, "Soporte", "Cuello", bisel=0.01)
# placa de anclaje atornillada a la franja inferior y eje de inclinación
prisma("Anclaje", rrect(0.62, 0.42, 0.06, 0, -0.95), -0.338, -0.39, "Soporte", "Cuello", bisel=0.008)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.055, radius2=0.055, depth=0.46)
bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.radians(90), 3, "Y"))
bmesh.ops.translate(bm, verts=bm.verts, vec=B(0, -0.92, -0.42))
objeto("Bisagra", bm, "Soporte", "Cuello")

# base de 193,9 mm de fondo según la ficha: de z = +0,50 a z = -1,44
BASE_INF = [(-1.36, 0.5), (1.36, 0.5), (1.62, -0.32), (1.06, -1.44), (-1.06, -1.44), (-1.62, -0.32)]
BASE_SUP = [(x * 0.93, -0.47 + (z + 0.47) * 0.9) for x, z in BASE_INF]
loft_vertical("Base", BASE_INF, -2.685, BASE_SUP, -2.6, "Soporte", "Base", bisel=0.014)
# tacos de goma bajo la base
for fx, fz in ((-1.2, 0.35), (1.2, 0.35), (-0.9, -1.25), (0.9, -1.25)):
    disco_h = [(fx + 0.07 * math.cos(2 * math.pi * i / 16), fz + 0.07 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    loft_vertical(f"Taco{fx}{fz}", disco_h, -2.69, disco_h, -2.684, "Hueco", "Base")


# ---------------------------------------------------------------- exportar

os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=SALIDA, export_format="GLB", export_apply=True,
                          export_yup=True, export_cameras=False, export_lights=False)
print("GLB:", SALIDA, os.path.getsize(SALIDA), "bytes")

if RENDERS:
    os.makedirs(RENDERS, exist_ok=True)
    escena.render.engine = "BLENDER_EEVEE"
    escena.render.resolution_x = escena.render.resolution_y = 900
    mundo = bpy.data.worlds.new("Mundo")
    mundo.color = (0.55, 0.55, 0.58)
    escena.world = mundo
    for nombre, loc, energia in (("Clave", (-6, -8, 7), 2500), ("Relleno", (7, 6, 4), 1200), ("Bajo", (0, -4, -6), 600)):
        luz = bpy.data.lights.new(nombre, "AREA")
        luz.energy = energia
        luz.size = 6
        ob = bpy.data.objects.new(nombre, luz)
        ob.location = loc
        escena.collection.objects.link(ob)
        ob.rotation_euler = (ob.location * -1).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara"))
    escena.collection.objects.link(cam)
    escena.camera = cam
    from mathutils import Vector
    vistas = {"frente": (5.5, -11, 1.0), "trasera": (0, 12, 0.2), "abajo": (-2, 7, -7)}
    for nombre, pos in vistas.items():
        cam.location = pos
        cam.rotation_euler = (Vector((0, 0, -0.6)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        escena.render.filepath = os.path.join(RENDERS, nombre + ".png")
        bpy.ops.render.render(write_still=True)
    print("Renders en", RENDERS)
