# compiler.py
# Compilador universal para BrickScript (version UX inclusiva)
# Uso: python compiler.py <archivo_entrada.brick>

from __future__ import print_function

import sys
import re
import json

try:
    basestring
except NameError:
    basestring = str

def quitar_comentario_linea(linea):
    indice = linea.find('#')
    while indice != -1:
        posible_hex = linea[indice:indice + 7]
        siguiente = linea[indice + 7:indice + 8]
        if re.match(r'#[0-9A-Fa-f]{6}$', posible_hex) and (not siguiente or not siguiente.isalnum()):
            indice = linea.find('#', indice + 1)
            continue
        if indice == 0 or linea[indice - 1].isspace():
            return linea[:indice]
        indice = linea.find('#', indice + 1)
    return linea

def lexer(codigo_fuente):
    codigo_fuente = '\n'.join([quitar_comentario_linea(linea) for linea in codigo_fuente.splitlines()])
    token_regex = r'#[0-9A-Fa-f]{6}|\b[A-Za-z_]+\b|\d+|[\[\](),:{}=]'
    tokens = re.findall(token_regex, codigo_fuente)
    return tokens

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.posicion = 0
        self.ast = {"tipo_juego": None, "config": {}, "shapes": {}, "events": {}}

    def parse(self):
        while self.posicion < len(self.tokens):
            token_actual = self.tokens[self.posicion]
            if token_actual == 'GAME_TYPE':
                self.parsear_tipo_juego()
            elif token_actual == 'GAME_GRID':
                self.parsear_grid()
            elif token_actual == 'ACCESSIBILITY':
                self.parsear_accessibility()
            elif token_actual == 'COMPONENT':
                self.parsear_component()
            elif token_actual in self.claves_configuracion():
                self.parsear_configuracion_ux()
            elif token_actual == 'DEFINE':
                self.parsear_shape()
            elif token_actual == 'ON':
                self.parsear_evento()
            else:
                self.posicion += 1
        return self.ast

    def consumir(self, token_esperado=None):
        if self.posicion < len(self.tokens):
            token = self.tokens[self.posicion]
            if token_esperado and token != token_esperado:
                raise Exception("Error de sintaxis: Se esperaba '" + token_esperado + "' pero se encontro '" + token + "'")
            self.posicion += 1
            return token
        if token_esperado:
            raise Exception("Error de sintaxis: Se esperaba '" + token_esperado + "' pero se llego al final del archivo.")
        return None

    def parsear_tipo_juego(self):
        self.consumir('GAME_TYPE')
        self.ast['tipo_juego'] = self.consumir()

    def parsear_grid(self):
        self.consumir('GAME_GRID')
        self.consumir('(')
        ancho = int(self.consumir())
        self.consumir(',')
        alto = int(self.consumir())
        self.consumir(')')
        self.ast['config']['grid_size'] = [ancho, alto]

    def claves_configuracion(self):
        return [
            'COLOR_CONTRAST', 'PATTERN_TYPE', 'TICK_MULTIPLIER', 'CELL_SIZE',
            'AUDIO_FEEDBACK', 'FREQ_SCALE', 'HIGH_CONTRAST', 'RENDER_MODE',
            'TEXT_SIZE', 'TUTORIAL', 'DANGER_ALERT', 'PROXIMITY_AUDIO',
            'BOARD_SCANNER'
        ]

    def consumir_igual_opcional(self):
        if self.posicion < len(self.tokens) and self.tokens[self.posicion] == '=':
            self.consumir('=')

    def normalizar_valor(self, valor):
        if isinstance(valor, basestring) and valor.isdigit():
            return int(valor)
        return valor

    def parsear_configuracion_ux(self):
        clave = self.consumir()
        self.consumir_igual_opcional()
        valor = self.consumir()
        nombres_config = {
            'COLOR_CONTRAST': 'color_contrast',
            'PATTERN_TYPE': 'pattern_type',
            'TICK_MULTIPLIER': 'tick_multiplier',
            'CELL_SIZE': 'cell_size',
            'AUDIO_FEEDBACK': 'audio_feedback',
            'FREQ_SCALE': 'freq_scale',
            'HIGH_CONTRAST': 'color_contrast',
            'RENDER_MODE': 'render_mode',
            'TEXT_SIZE': 'text_size',
            'TUTORIAL': 'tutorial',
            'DANGER_ALERT': 'danger_alert',
            'PROXIMITY_AUDIO': 'proximity_audio',
            'BOARD_SCANNER': 'board_scanner'
        }
        nombre = nombres_config.get(clave, clave.lower())
        if clave == 'HIGH_CONTRAST':
            valor = 'HIGH' if valor == 'ON' else 'DEFAULT'
        elif clave == 'RENDER_MODE' and valor == 'PATTERN':
            self.ast['config']['pattern_type'] = self.ast['config'].get('pattern_type', 'STRIPES')
        valor = self.normalizar_valor(valor)
        self.ast['config'][nombre] = valor
        if clave == 'FREQ_SCALE' and self.posicion < len(self.tokens) and self.tokens[self.posicion] == 'HZ':
            self.consumir('HZ')

    def parsear_accessibility(self):
        self.consumir('ACCESSIBILITY')
        self.ast['config']['accessibility'] = 'ON'
        while self.posicion < len(self.tokens):
            token_actual = self.tokens[self.posicion]
            if token_actual in ['DEFINE', 'ON', 'COMPONENT', 'GAME_TYPE', 'GAME_GRID']:
                return
            if token_actual == 'END':
                self.consumir('END')
                return
            if token_actual in self.claves_configuracion():
                self.parsear_configuracion_ux()
            else:
                self.posicion += 1

    def parsear_component(self):
        self.consumir('COMPONENT')
        nombre = self.consumir()
        estilo = {}
        if self.posicion < len(self.tokens) and self.tokens[self.posicion] == '{':
            self.consumir('{')
            while self.posicion < len(self.tokens) and self.tokens[self.posicion] != '}':
                clave = self.consumir().lower()
                if self.posicion < len(self.tokens) and self.tokens[self.posicion] == ':':
                    self.consumir(':')
                valor = self.consumir()
                if clave in ['forma', 'shape', 'tipo_forma']:
                    clave = 'shape'
                elif clave in ['textura', 'pattern', 'patron']:
                    clave = 'pattern'
                estilo[clave] = self.normalizar_valor(valor)
                if self.posicion < len(self.tokens) and self.tokens[self.posicion] == ',':
                    self.consumir(',')
            self.consumir('}')
        if 'components' not in self.ast['config']:
            self.ast['config']['components'] = {}
        self.ast['config']['components'][nombre] = estilo

    def parsear_shape(self):
        self.consumir('DEFINE')
        self.consumir('SHAPE')
        nombre_shape = self.consumir()
        self.consumir(':')
        estados = []
        while self.posicion < len(self.tokens) and self.tokens[self.posicion] == 'STATE':
            self.consumir('STATE')
            self.consumir()
            self.consumir(':')
            matriz = []
            while self.posicion < len(self.tokens) and self.tokens[self.posicion] == '[':
                fila = []
                self.consumir('[')
                while self.tokens[self.posicion] != ']':
                    fila.append(int(self.consumir()))
                    if self.tokens[self.posicion] == ',': self.consumir(',')
                self.consumir(']')
                matriz.append(fila)
            estados.append(matriz)
        self.consumir('END')
        self.ast['shapes'][nombre_shape] = estados

    # --- FUNCION CORREGIDA ---
    def parsear_evento(self):
        self.consumir('ON')
        nombre_evento = 'ON_' + self.consumir()
        self.consumir(':')
        acciones = []
        while self.posicion < len(self.tokens) and self.tokens[self.posicion] != 'END':
            verbo = self.consumir()
            
            # Si el comando es de una sola palabra, lo anadimos y continuamos
            if verbo == 'GAME_OVER':
                acciones.append({'accion': verbo, 'objeto': None, 'params': []})
                continue
            
            # Si no, parseamos el resto de la accion
            objeto = self.consumir()
            params = []
            if self.posicion < len(self.tokens) and self.tokens[self.posicion] == 'AT':
                self.consumir('AT')
                if self.tokens[self.posicion] == 'RANDOM':
                    params.append(self.consumir())
                else:
                    self.consumir('(')
                    x = int(self.consumir())
                    self.consumir(',')
                    y = int(self.consumir())
                    self.consumir(')')
                    params.append([x, y])
            elif self.posicion < len(self.tokens) and self.tokens[self.posicion] not in ['END', 'ON', 'DEFINE', 'SPAWN', 'MOVE', 'ROTATE', 'INCREASE_SCORE', 'SET_DIRECTION', 'GROW', 'GAME_OVER']:
                params.append(self.consumir())
            acciones.append({'accion': verbo, 'objeto': objeto, 'params': params})
        self.consumir('END')
        self.ast['events'][nombre_evento] = acciones

COLORES_VALIDOS = {
    'BLACK': '#000000',
    'WHITE': '#FFFFFF',
    'YELLOW': '#FFFF00',
    'CYAN': '#00E5FF',
    'GREEN': '#00D084',
    'RED': '#FF3B30',
    'ORANGE': '#FF8C00',
    'BLUE': '#4C7DFF',
    'PURPLE': '#B45CFF',
    'MAGENTA': '#FF4FD8'
}

def normalizar_color(color):
    if not isinstance(color, basestring):
        return None
    if re.match(r'^#[0-9A-Fa-f]{6}$', color):
        return color.upper()
    return COLORES_VALIDOS.get(color.upper())

def luminancia_relativa(hex_color):
    canales = []
    for i in [1, 3, 5]:
        valor = int(hex_color[i:i + 2], 16) / 255.0
        if valor <= 0.03928:
            canales.append(valor / 12.92)
        else:
            canales.append(((valor + 0.055) / 1.055) ** 2.4)
    return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]

def relacion_contraste(color_a, color_b):
    lum_a = luminancia_relativa(color_a)
    lum_b = luminancia_relativa(color_b)
    claro = max(lum_a, lum_b)
    oscuro = min(lum_a, lum_b)
    return (claro + 0.05) / (oscuro + 0.05)

def validar_contraste_ux(ast):
    config = ast.get('config', {})
    componentes = config.get('components', {})
    if not componentes:
        return
    fondo = '#000000' if config.get('color_contrast') == 'HIGH' else '#111111'
    minimo = 3.0
    for nombre, estilo in componentes.items():
        color = normalizar_color(estilo.get('color'))
        if color is None:
            continue
        contraste = relacion_contraste(color, fondo)
        if contraste < minimo:
            raise Exception(
                "Contraste insuficiente en COMPONENT " + nombre +
                ": relacion %.2f:1. Usa un color con minimo %.1f:1 sobre el fondo." % (contraste, minimo)
            )

def generar_codigo(ast, archivo_salida):
    with open(archivo_salida, 'w') as f:
        json.dump(ast, f, indent=2)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python compiler.py <archivo_entrada.brick>")
        sys.exit(1)
    archivo_entrada = sys.argv[1]
    archivo_salida = archivo_entrada.replace('.brick', '.json')
    print("Compilando " + archivo_entrada + "...")
    try:
        with open(archivo_entrada, 'r') as f:
            codigo = f.read()
        tokens = lexer(codigo)
        parser = Parser(tokens)
        ast = parser.parse()
        validar_contraste_ux(ast)
        generar_codigo(ast, archivo_salida)
        print("Compilacion exitosa! Archivo de juego creado en " + archivo_salida)
    except Exception as e:
        print("\n!!! ERROR DE COMPILACION !!!")
        print(str(e))
        print("\nSugerencias:")
        print("- Revisa que el archivo tenga GAME_TYPE, GAME_GRID y END en cada bloque.")
        print("- Las etiquetas UX van despues de GAME_GRID y antes de DEFINE SHAPE.")
        print("- Ejemplos validos: COLOR_CONTRAST HIGH, TICK_MULTIPLIER 2, ACCESSIBILITY ... END.")
        print("- Si usas COMPONENT, revisa que el color tenga contraste suficiente sobre el fondo.")
        sys.exit(1)
