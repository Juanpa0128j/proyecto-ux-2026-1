# -*- coding: utf-8 -*-
# runtime.py
# Motor grafico para BrickScript con soporte UX inclusivo y compatibilidad
# con los juegos originales.

from __future__ import print_function

import sys
import json
import time
import random
import threading

try:
    import Tkinter as tk
    import tkMessageBox
except ImportError:
    import tkinter as tk
    from tkinter import messagebox as tkMessageBox

try:
    import winsound
except ImportError:
    winsound = None


class Juego:
    def __init__(self, datos_juego):
        self.datos_juego = datos_juego
        self.tipo_juego = self.datos_juego.get('tipo_juego', 'TETRIS')
        self.config = self.datos_juego.get('config', {})
        self.ancho = self.config.get('grid_size', [10, 20])[0]
        self.alto = self.config.get('grid_size', [10, 20])[1]

        self.es_inclusivo = self.config.get('accessibility') == 'ON' or len(self.config.keys()) > 1
        self.color_contrast = self.config.get('color_contrast', 'DEFAULT')
        self.pattern_type = self.config.get('pattern_type', 'SOLID')
        self.render_mode = self.config.get('render_mode', 'PATTERN' if self.pattern_type != 'SOLID' else 'SOLID')
        self.audio_feedback = self.config.get('audio_feedback', 'OFF') == 'ON'
        self.taman_celda = int(self.config.get('cell_size', 25))
        self.tick_multiplier = max(1, int(self.config.get('tick_multiplier', 1)))
        self.freq_scale = int(self.config.get('freq_scale', 900))
        self.text_size = int(self.config.get('text_size', 14 if self.es_inclusivo else 11))
        self.tutorial = self.config.get('tutorial', 'ON' if self.es_inclusivo else 'OFF') == 'ON'
        self.danger_alert = self.config.get('danger_alert', 'ON' if self.es_inclusivo else 'OFF') == 'ON'
        self.proximity_audio = self.config.get('proximity_audio', 'ON' if self.es_inclusivo else 'OFF') == 'ON'
        self.board_scanner = self.config.get('board_scanner', 'ON' if self.es_inclusivo else 'OFF') == 'ON'
        self.componentes = self.config.get('components', {})
        self.factor_ritmo_usuario = 1.0

        self.fondo_canvas = '#000000' if self.color_contrast == 'HIGH' else '#111111'
        self.fondo_panel = '#101010' if self.color_contrast == 'HIGH' else '#222222'
        self.color_texto = '#FFFFFF' if self.color_contrast == 'HIGH' else '#DDDDDD'
        self.color_secundario = '#D8D8D8' if self.color_contrast == 'HIGH' else '#AAAAAA'

        self.ancho_canvas = self.ancho * self.taman_celda
        self.alto_canvas = self.alto * self.taman_celda

        self.root = tk.Tk()
        self.root.title("BrickScript - " + self.tipo_juego)
        self.root.protocol("WM_DELETE_WINDOW", self.cerrar_ventana)

        self.canvas = tk.Canvas(
            self.root,
            width=self.ancho_canvas,
            height=self.alto_canvas,
            bg=self.fondo_canvas,
            highlightthickness=0
        )
        self.canvas.pack(side=tk.LEFT, padx=10, pady=10)

        self.marco_score = tk.Frame(self.root, width=220, height=self.alto_canvas, bg=self.fondo_panel)
        self.marco_score.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)
        self.marco_score.pack_propagate(False)

        self.label_score = tk.Label(
            self.marco_score,
            text="PUNTUACION\n0",
            bg=self.fondo_panel,
            fg=self.color_texto,
            font=('Consolas', self.text_size + 4, 'bold')
        )
        self.label_score.pack(pady=18, padx=10)

        self.label_estado = tk.Label(
            self.marco_score,
            text="Estado: listo",
            bg=self.fondo_panel,
            fg='#FFFF00' if self.color_contrast == 'HIGH' else '#FFFFFF',
            font=('Consolas', self.text_size, 'bold'),
            wraplength=190,
            justify=tk.LEFT
        )
        self.label_estado.pack(pady=10, padx=10, anchor='w')

        self.label_velocidad = tk.Label(
            self.marco_score,
            text="Ritmo: base",
            bg=self.fondo_panel,
            fg=self.color_secundario,
            font=('Consolas', self.text_size),
            wraplength=190,
            justify=tk.LEFT
        )
        self.label_velocidad.pack(pady=8, padx=10, anchor='w')

        self.label_accesibilidad = tk.Label(
            self.marco_score,
            text="Accesibilidad: base",
            bg=self.fondo_panel,
            fg=self.color_secundario,
            font=('Consolas', max(9, self.text_size - 2)),
            wraplength=190,
            justify=tk.LEFT
        )
        self.label_accesibilidad.pack(pady=8, padx=10, anchor='w')

        self.label_controles = tk.Label(
            self.marco_score,
            text=self.texto_controles(),
            bg=self.fondo_panel,
            fg=self.color_secundario,
            font=('Consolas', max(9, self.text_size - 2)),
            wraplength=190,
            justify=tk.LEFT
        )
        self.label_controles.pack(pady=16, padx=10, anchor='w')

        self.root.bind('<Key>', self.manejar_input_gui)

        self.timer_id = None
        self.ultimo_sonar = 0
        self.ultimo_tono_altura = 0
        self.scan_visual_hasta = 0
        self.scan_columnas = []
        self.input_bloqueado_visual_hasta = 0
        self.input_bloqueado_motivo = ""
        self.reiniciar_juego(mostrar_estado=False)

    def texto_controles(self):
        texto = "CONTROLES\nFlechas: mover"
        if self.tipo_juego == 'TETRIS':
            texto += " / rotar\nEspacio: escaner"
        else:
            texto += "\n"
        texto += "\nP: pausa\n+/-: velocidad en pausa\nR: reiniciar\nQ: salir"
        return texto

    def reiniciar_juego(self, mostrar_estado=True):
        self.grid = [[0 for _ in range(self.ancho)] for _ in range(self.alto)]
        self.puntuacion = 0
        self.juego_terminado = False
        self.pausado = False
        self.tutorial_activo = self.tutorial
        self.crecimiento_pendiente = 0
        self.timer_gravedad = 0
        self.estado = "Pulsa Espacio para iniciar" if self.tutorial_activo else "Listo"
        self.alerta = ""
        self.input_bloqueado_visual_hasta = 0
        self.input_bloqueado_motivo = ""

        if self.tipo_juego == 'TETRIS':
            self.pieza_actual = None
            self.pieza_actual_nombre = None
            self.pieza_x, self.pieza_y, self.pieza_rotacion = 0, 0, 0
            self.velocidad_base = 0.4 * self.tick_multiplier

        if self.tipo_juego == 'SNAKE':
            self.serpiente_cuerpo = []
            self.serpiente_direccion = (1, 0)
            self.posicion_comida = None
            self.velocidad_base = 0.15 * self.tick_multiplier

        self.velocidad_gravedad = self.velocidad_base * self.factor_ritmo_usuario
        self.ejecutar_evento('ON_START')
        if mostrar_estado:
            self.estado = "Juego reiniciado"
        self.dibujar()

    def run(self):
        self.root.after(50, self.game_loop)
        self.root.mainloop()

    def game_loop(self):
        self.actualizar_velocidad_adaptativa()

        if not self.juego_terminado and not self.pausado and not self.tutorial_activo:
            self.timer_gravedad += 0.05
            if self.timer_gravedad >= self.velocidad_gravedad:
                self.timer_gravedad = 0
                self.ejecutar_evento('ON_TICK')
                if self.tipo_juego == 'SNAKE':
                    self.emitir_sonar_snake()

        self.dibujar()
        self.timer_id = self.root.after(50, self.game_loop)

    def cerrar_ventana(self):
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
        self.root.destroy()
        sys.exit(0)

    def manejar_input_gui(self, event):
        key = event.keysym.upper()

        if key == 'Q':
            self.cerrar_ventana()
            return
        if key == 'R':
            self.reiniciar_juego()
            return
        if key == 'P':
            self.alternar_pausa()
            return
        if self.pausado and key in ['PLUS', 'EQUAL', 'KP_ADD', 'ADD']:
            self.ajustar_velocidad_usuario(-0.1)
            return
        if self.pausado and key in ['MINUS', 'KP_SUBTRACT', 'SUBTRACT', 'UNDERSCORE']:
            self.ajustar_velocidad_usuario(0.1)
            return

        if self.juego_terminado:
            return

        if self.tutorial_activo:
            self.tutorial_activo = False
            self.estado = "Juego iniciado"
            if key in ['SPACE', 'RETURN']:
                return

        if self.pausado:
            return

        if key == 'SPACE' and self.tipo_juego == 'TETRIS' and self.board_scanner:
            self.tetris_escanear_tablero()
            return

        evento = None
        if key == 'UP':
            evento = 'ON_KEY_UP'
        elif key == 'DOWN':
            evento = 'ON_KEY_DOWN'
        elif key == 'LEFT':
            evento = 'ON_KEY_LEFT'
        elif key == 'RIGHT':
            evento = 'ON_KEY_RIGHT'

        if evento:
            self.ejecutar_evento(evento)

    def alternar_pausa(self):
        if self.juego_terminado:
            return
        if self.tutorial_activo:
            self.tutorial_activo = False
        self.pausado = not self.pausado
        self.estado = "Pausa activa" if self.pausado else "Juego reanudado"
        self.emitir_feedback('PAUSE')

    def ajustar_velocidad_usuario(self, delta):
        self.factor_ritmo_usuario = max(0.5, min(2.0, self.factor_ritmo_usuario + delta))
        porcentaje = int(round(100.0 / self.factor_ritmo_usuario))
        if delta < 0:
            self.estado = "Velocidad aumentada: " + str(porcentaje) + "%"
        else:
            self.estado = "Velocidad reducida: " + str(porcentaje) + "%"
        self.actualizar_velocidad_adaptativa()
        self.emitir_feedback('KEY')
        self.dibujar()

    def actualizar_velocidad_adaptativa(self):
        self.velocidad_gravedad = self.velocidad_base * self.factor_ritmo_usuario
        self.alerta = ""

        if self.tipo_juego == 'SNAKE' and self.danger_alert and self.snake_riesgo_colision():
            self.velocidad_gravedad = self.velocidad_gravedad * 1.6
            self.alerta = "RIESGO CERCANO"
            if not self.juego_terminado:
                self.estado = "Riesgo cercano: el ritmo baja"

        if self.tipo_juego == 'TETRIS' and self.danger_alert and self.tetris_zona_critica():
            self.velocidad_gravedad = self.velocidad_gravedad * 1.35
            self.alerta = "ZONA CRITICA"
            if not self.juego_terminado:
                self.estado = "Zona critica: revisa la pila"

    def dibujar(self):
        self.canvas.delete("all")
        colores = self.obtener_colores()

        self.dibujar_cuadricula_base()

        if self.tipo_juego == 'TETRIS':
            self.dibujar_tetris(colores)
        elif self.tipo_juego == 'SNAKE':
            self.dibujar_snake(colores)

        self.dibujar_alertas()
        self.dibujar_overlay_estado()
        self.actualizar_panel()

    def dibujar_cuadricula_base(self):
        if self.color_contrast != 'HIGH':
            return
        color = '#222222'
        for x in range(self.ancho + 1):
            px = x * self.taman_celda
            self.canvas.create_line(px, 0, px, self.alto_canvas, fill=color)
        for y in range(self.alto + 1):
            py = y * self.taman_celda
            self.canvas.create_line(0, py, self.ancho_canvas, py, fill=color)

    def dibujar_tetris(self, colores):
        for y in range(self.alto):
            for x in range(self.ancho):
                if self.grid[y][x] != 0:
                    nombre = self.grid[y][x] if isinstance(self.grid[y][x], basestring) else 'GRID'
                    estilo = self.obtener_estilo_bloque(nombre, colores['grid_fija'])
                    self.dibujar_celda(x, y, estilo)

        if self.pieza_actual:
            matriz_pieza = self.pieza_actual[self.pieza_rotacion]
            estilo = self.obtener_estilo_bloque(self.pieza_actual_nombre, colores['pieza'])
            for y_offset, fila in enumerate(matriz_pieza):
                for x_offset, celda in enumerate(fila):
                    if celda == 1:
                        self.dibujar_celda(self.pieza_x + x_offset, self.pieza_y + y_offset, estilo)

        if self.tetris_zona_critica():
            y_linea = min(4, self.alto) * self.taman_celda
            self.canvas.create_line(0, y_linea, self.ancho_canvas, y_linea, fill='#FF3B30', width=3)

        if time.time() < self.scan_visual_hasta:
            for x in self.scan_columnas:
                x1 = x * self.taman_celda
                self.canvas.create_rectangle(x1, 0, x1 + self.taman_celda, self.alto_canvas, outline='#FFFF00', width=3)

        self.dibujar_input_bloqueado()

    def dibujar_snake(self, colores):
        if self.posicion_comida:
            estilo_comida = self.obtener_estilo_componente(
                ['FOOD', 'SNAKE_FOOD'],
                {'color': colores['food'], 'shape': 'CROSS', 'pattern': 'SOLID'}
            )
            x, y = self.posicion_comida
            self.dibujar_celda(x, y, estilo_comida)

        for i, segmento in enumerate(self.serpiente_cuerpo):
            x, y = segmento
            if i == 0:
                estilo = self.obtener_estilo_componente(
                    ['SNAKE_HEAD', 'HEAD'],
                    {'color': colores['snake_cabeza'], 'shape': 'CIRCLE', 'pattern': 'DOTS'}
                )
            else:
                estilo = self.obtener_estilo_componente(
                    ['SNAKE_BODY', 'BODY'],
                    {'color': colores['snake_cuerpo'], 'shape': 'SQUARE', 'pattern': 'SOLID'}
                )
            self.dibujar_celda(x, y, estilo)

        if self.danger_alert and self.snake_riesgo_colision() and self.serpiente_cuerpo:
            cabeza_x, cabeza_y = self.serpiente_cuerpo[0]
            dir_x, dir_y = self.serpiente_direccion
            self.dibujar_halo_riesgo(cabeza_x + dir_x, cabeza_y + dir_y)

    def dibujar_alertas(self):
        borde = '#FF3B30' if self.alerta else ('#FFFFFF' if self.color_contrast == 'HIGH' else '#444444')
        ancho = 4 if self.alerta else 2
        self.canvas.create_rectangle(1, 1, self.ancho_canvas - 1, self.alto_canvas - 1, outline=borde, width=ancho)

    def dibujar_overlay_estado(self):
        if self.tutorial_activo:
            texto = "Tutorial inicial\nFlechas para jugar\nP para pausar\nR para reiniciar\nEspacio para iniciar"
        elif self.pausado:
            porcentaje = int(round(100.0 / self.factor_ritmo_usuario))
            texto = "PAUSA\nP para continuar\n+ aumentar velocidad\n- reducir velocidad\nVelocidad: " + str(porcentaje) + "%"
        elif self.juego_terminado:
            texto = "GAME OVER\nPuntuacion: " + str(self.puntuacion) + "\nR para reiniciar\nQ para salir"
        else:
            return

        cx = self.ancho_canvas / 2
        cy = self.alto_canvas / 2
        self.canvas.create_rectangle(cx - 150, cy - 105, cx + 150, cy + 105, fill='#000000', outline='#FFFFFF', width=3)
        self.canvas.create_text(cx, cy, text=texto, fill='#FFFFFF', font=('Consolas', self.text_size + 2, 'bold'), width=270)

    def actualizar_panel(self):
        self.label_score.config(text="PUNTUACION\n" + str(self.puntuacion))
        estado = self.estado
        if self.alerta:
            estado = self.alerta + "\n" + estado
        self.label_estado.config(text="Estado: " + estado)
        porcentaje = int(round(100.0 / self.factor_ritmo_usuario))
        self.label_velocidad.config(text="Ritmo: %.2fs por tick\nVelocidad manual: %d%%" % (self.velocidad_gravedad, porcentaje))
        modo = "alto contraste" if self.color_contrast == 'HIGH' else "base"
        patron = self.pattern_type if self.render_mode == 'PATTERN' else 'SOLID'
        audio = "audio ON" if self.audio_feedback and winsound is not None else "audio OFF"
        self.label_accesibilidad.config(text="Accesibilidad: %s\nPatron: %s\n%s" % (modo, patron, audio))

    def obtener_colores(self):
        if self.color_contrast == 'HIGH':
            return {
                'grid_fija': '#F2F2F2',
                'pieza': '#00E5FF',
                'snake_cabeza': '#FFFF00',
                'snake_cuerpo': '#00E5FF',
                'food': '#FFFFFF'
            }
        return {
            'grid_fija': '#343434',
            'pieza': '#00FFFF',
            'snake_cabeza': '#00FF00',
            'snake_cuerpo': '#33CC33',
            'food': '#FF0000'
        }

    def color_por_nombre(self, color):
        mapa = {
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
        if not color:
            return color
        if isinstance(color, basestring) and color.startswith('#'):
            return color
        return mapa.get(color, color)

    def obtener_estilo_componente(self, nombres, defecto):
        for nombre in nombres:
            if nombre in self.componentes:
                estilo = defecto.copy()
                for clave, valor in self.componentes[nombre].items():
                    if clave == 'color':
                        estilo[clave] = self.color_por_nombre(valor)
                    else:
                        estilo[clave] = valor
                return estilo
        return defecto

    def obtener_estilo_bloque(self, nombre, color_defecto):
        patrones = {
            'I_PIECE': 'STRIPES',
            'O_PIECE': 'GRID',
            'S_PIECE': 'DOTS',
            'Z_PIECE': 'DOTS',
            'T_PIECE': 'CROSS',
            'J_PIECE': 'BACK_STRIPES',
            'L_PIECE': 'BACK_STRIPES',
            'GRID': 'GRID'
        }
        colores = {
            'I_PIECE': '#00E5FF',
            'O_PIECE': '#FFD400',
            'S_PIECE': '#00D084',
            'Z_PIECE': '#FF4B4B',
            'T_PIECE': '#FF4FD8',
            'J_PIECE': '#4C7DFF',
            'L_PIECE': '#FF8C00',
            'GRID': color_defecto
        }
        estilo = {
            'color': colores.get(nombre, color_defecto),
            'shape': 'SQUARE',
            'pattern': patrones.get(nombre, self.pattern_type)
        }
        if self.render_mode != 'PATTERN':
            estilo['pattern'] = 'SOLID'
        return self.obtener_estilo_componente([nombre], estilo)

    def obtener_stipple(self, patron):
        if self.render_mode != 'PATTERN':
            return ''
        if patron == 'DOTS':
            return 'gray25'
        if patron == 'GRID':
            return 'gray50'
        if patron in ['STRIPES', 'BACK_STRIPES']:
            return 'gray75'
        return ''

    def dibujar_celda(self, x, y, estilo):
        if x < 0 or y < 0 or x >= self.ancho or y >= self.alto:
            return

        ts = self.taman_celda
        x1, y1 = x * ts, y * ts
        x2, y2 = x1 + ts, y1 + ts
        color = self.color_por_nombre(estilo.get('color', '#FFFFFF'))
        figura = estilo.get('shape', 'SQUARE')
        patron = estilo.get('pattern', 'SOLID')
        borde = '#FFFFFF' if self.color_contrast == 'HIGH' else '#000000'
        ancho_borde = 3 if self.color_contrast == 'HIGH' else 1
        stipple = self.obtener_stipple(patron)

        opciones = {'fill': color, 'outline': borde, 'width': ancho_borde}
        if stipple:
            opciones['stipple'] = stipple

        if figura in ['CIRCLE', 'OVAL']:
            self.canvas.create_oval(x1 + 2, y1 + 2, x2 - 2, y2 - 2, **opciones)
            self.dibujar_patron_interno(x1, y1, x2, y2, patron)
        elif figura == 'TRIANGLE':
            self.canvas.create_polygon((x1 + x2) / 2, y1 + 3, x2 - 3, y2 - 3, x1 + 3, y2 - 3, **opciones)
            self.dibujar_patron_interno(x1, y1, x2, y2, patron)
        elif figura == 'CROSS':
            self.canvas.create_oval(x1 + 2, y1 + 2, x2 - 2, y2 - 2, fill=self.fondo_canvas, outline=borde, width=ancho_borde)
            self.canvas.create_line(x1 + 4, y1 + 4, x2 - 4, y2 - 4, fill=color, width=5)
            self.canvas.create_line(x1 + 4, y2 - 4, x2 - 4, y1 + 4, fill=color, width=5)
            self.canvas.create_line((x1 + x2) / 2, y1 + 4, (x1 + x2) / 2, y2 - 4, fill=color, width=4)
            self.canvas.create_line(x1 + 4, (y1 + y2) / 2, x2 - 4, (y1 + y2) / 2, fill=color, width=4)
        else:
            self.canvas.create_rectangle(x1, y1, x2, y2, **opciones)
            self.dibujar_patron_interno(x1, y1, x2, y2, patron)

    def dibujar_patron_interno(self, x1, y1, x2, y2, patron):
        if self.color_contrast != 'HIGH' or self.render_mode != 'PATTERN':
            return
        tinta = '#000000'
        if patron == 'STRIPES':
            self.canvas.create_line(x1 + 4, y2 - 4, x2 - 4, y1 + 4, fill=tinta, width=2)
            self.canvas.create_line(x1 + 10, y2 - 4, x2 - 4, y1 + 10, fill=tinta, width=2)
        elif patron == 'BACK_STRIPES':
            self.canvas.create_line(x1 + 4, y1 + 4, x2 - 4, y2 - 4, fill=tinta, width=2)
            self.canvas.create_line(x1 + 10, y1 + 4, x2 - 4, y2 - 10, fill=tinta, width=2)
        elif patron == 'DOTS':
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            r = max(3, self.taman_celda / 8)
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=tinta, outline=tinta)
        elif patron == 'GRID':
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            self.canvas.create_line(cx, y1 + 3, cx, y2 - 3, fill=tinta, width=2)
            self.canvas.create_line(x1 + 3, cy, x2 - 3, cy, fill=tinta, width=2)
        elif patron == 'CROSS':
            self.canvas.create_line(x1 + 5, y1 + 5, x2 - 5, y2 - 5, fill=tinta, width=2)
            self.canvas.create_line(x1 + 5, y2 - 5, x2 - 5, y1 + 5, fill=tinta, width=2)

    def dibujar_halo_riesgo(self, x, y):
        ts = self.taman_celda
        x1, y1 = x * ts, y * ts
        x2, y2 = x1 + ts, y1 + ts
        self.canvas.create_oval(x1 + 1, y1 + 1, x2 - 1, y2 - 1, outline='#FF3B30', width=4)

    def marcar_input_bloqueado(self, motivo):
        self.input_bloqueado_visual_hasta = time.time() + 0.45
        self.input_bloqueado_motivo = motivo

    def dibujar_input_bloqueado(self):
        if time.time() >= self.input_bloqueado_visual_hasta:
            return
        color = '#FF3B30'
        margen = 5
        self.canvas.create_rectangle(
            margen,
            margen,
            self.ancho_canvas - margen,
            self.alto_canvas - margen,
            outline=color,
            width=5
        )
        self.canvas.create_text(
            self.ancho_canvas / 2,
            max(24, self.taman_celda),
            text=self.input_bloqueado_motivo,
            fill=color,
            font=('Consolas', self.text_size + 2, 'bold')
        )

    def ejecutar_evento(self, nombre_evento):
        if nombre_evento not in self.datos_juego['events']:
            return
        for accion in self.datos_juego['events'][nombre_evento]:
            verbo, objeto = accion.get('accion'), accion.get('objeto')

            if verbo == 'INCREASE_SCORE':
                self.puntuacion += int(objeto)
                self.estado = "Puntaje actualizado"
                self.emitir_feedback('SCORE')
            elif verbo == 'GAME_OVER':
                self.emitir_feedback('COLLISION')
                self.estado = "Game Over. Pulsa R para reiniciar"
                self.juego_terminado = True

            if self.tipo_juego == 'TETRIS':
                if verbo == 'SPAWN':
                    self.tetris_spawn_pieza()
                elif verbo == 'MOVE':
                    self.tetris_mover_pieza(accion['params'][0])
                elif verbo == 'ROTATE':
                    self.tetris_rotar_pieza()

            if self.tipo_juego == 'SNAKE':
                if verbo == 'SPAWN' and objeto == 'PLAYER':
                    self.snake_spawn_jugador(accion)
                elif verbo == 'SPAWN' and objeto == 'FOOD':
                    self.snake_spawn_comida()
                elif verbo == 'MOVE' and objeto == 'PLAYER':
                    self.snake_mover_jugador()
                elif verbo == 'SET_DIRECTION':
                    self.snake_cambiar_direccion(objeto)
                elif verbo == 'GROW':
                    self.snake_crecer(accion)

    def emitir_feedback(self, tipo, frecuencia=None, duracion=None, secuencia=None):
        if not self.audio_feedback or winsound is None:
            return

        mapa = {
            'KEY': [(600, 45)],
            'PAUSE': [(500, 70)],
            'SCORE': [(900, 60), (1200, 70)],
            'FOOD': [(700, 50), (950, 50), (1250, 80)],
            'LINE': [(700, 80), (900, 80), (1100, 120)],
            'SPAWN': [(700, 60)],
            'LOCK': [(450, 80)],
            'COLLISION': [(180, 260)],
            'BLOCKED': [(220, 90)],
            'ROTATE_OK': [(1100, 45)],
            'ROTATE_BLOCKED': [(250, 100)],
            'CRITICAL': [(2000, 120)]
        }
        if secuencia is None:
            if frecuencia is not None:
                secuencia = [(frecuencia, duracion or 60)]
            else:
                secuencia = mapa.get(tipo, [(500, 50)])

        def sonar():
            try:
                for frecuencia_local, duracion_local in secuencia:
                    winsound.Beep(int(frecuencia_local), int(duracion_local))
                    time.sleep(0.03)
            except Exception:
                pass

        hilo = threading.Thread(target=sonar)
        hilo.setDaemon(True)
        hilo.start()

    def tetris_spawn_pieza(self):
        nombres = list(self.datos_juego['shapes'].keys())
        if not nombres:
            self.juego_terminado = True
            return
        self.pieza_actual_nombre = random.choice(nombres)
        self.pieza_actual = self.datos_juego['shapes'][self.pieza_actual_nombre]
        self.pieza_x, self.pieza_y, self.pieza_rotacion = self.ancho / 2 - 2, 0, 0
        self.estado = "Nueva pieza: " + self.pieza_actual_nombre
        self.emitir_tono_pieza(self.pieza_actual_nombre)
        if self.tetris_verificar_colision(self.pieza_x, self.pieza_y, self.pieza_rotacion):
            self.estado = "Game Over. Pulsa R para reiniciar"
            self.juego_terminado = True

    def emitir_tono_pieza(self, nombre):
        notas = {
            'I_PIECE': 262,
            'J_PIECE': 294,
            'L_PIECE': 330,
            'O_PIECE': 392,
            'S_PIECE': 440,
            'T_PIECE': 494,
            'Z_PIECE': 523
        }
        self.emitir_feedback('SPAWN', notas.get(nombre, 700), 90)

    def emitir_tetris_altura(self):
        if time.time() - self.ultimo_tono_altura < 0.12:
            return
        self.ultimo_tono_altura = time.time()
        proporcion = float(self.pieza_y) / max(1, self.alto - 1)
        frecuencia = max(180, int(self.freq_scale - (proporcion * 520)))
        self.emitir_feedback('HEIGHT', frecuencia, 35)

    def tetris_mover_pieza(self, direccion):
        if not self.pieza_actual:
            return
        dx, dy = 0, 0
        if direccion == 'LEFT':
            dx = -1
        elif direccion == 'RIGHT':
            dx = 1
        elif direccion == 'DOWN':
            dy = 1

        if not self.tetris_verificar_colision(self.pieza_x + dx, self.pieza_y + dy, self.pieza_rotacion):
            self.pieza_x += dx
            self.pieza_y += dy
            self.estado = "Accion aceptada: mover " + direccion
            self.emitir_feedback('KEY')
            if dy > 0:
                self.emitir_tetris_altura()
        elif dy > 0:
            self.estado = "Pieza fijada"
            self.tetris_fijar_pieza()
        else:
            self.estado = "Accion bloqueada: mover " + direccion
            self.marcar_input_bloqueado("INPUT BLOQUEADO")
            self.emitir_feedback('BLOCKED')

    def tetris_rotar_pieza(self):
        if not self.pieza_actual:
            return
        nueva_rotacion = (self.pieza_rotacion + 1) % len(self.pieza_actual)
        if not self.tetris_verificar_colision(self.pieza_x, self.pieza_y, nueva_rotacion):
            self.pieza_rotacion = nueva_rotacion
            self.estado = "Rotacion aceptada"
            self.emitir_feedback('ROTATE_OK')
        else:
            self.estado = "Rotacion bloqueada"
            self.marcar_input_bloqueado("ROTACION BLOQUEADA")
            self.emitir_feedback('ROTATE_BLOCKED')

    def tetris_fijar_pieza(self):
        matriz_pieza = self.pieza_actual[self.pieza_rotacion]
        for y_offset, fila in enumerate(matriz_pieza):
            for x_offset, celda in enumerate(fila):
                if celda == 1:
                    gy = self.pieza_y + y_offset
                    gx = self.pieza_x + x_offset
                    if 0 <= gy < self.alto and 0 <= gx < self.ancho:
                        self.grid[gy][gx] = self.pieza_actual_nombre or 1
        self.pieza_actual = None
        self.pieza_actual_nombre = None
        self.emitir_feedback('LOCK')
        self.tetris_limpiar_lineas()
        self.ejecutar_evento('ON_START')

    def tetris_verificar_colision(self, x, y, rotacion):
        if not self.pieza_actual:
            return False
        matriz_pieza = self.pieza_actual[rotacion]
        for y_offset, fila in enumerate(matriz_pieza):
            for x_offset, celda in enumerate(fila):
                if celda == 1:
                    nuevo_x, nuevo_y = x + x_offset, y + y_offset
                    if not (0 <= nuevo_x < self.ancho and 0 <= nuevo_y < self.alto and self.grid[nuevo_y][nuevo_x] == 0):
                        return True
        return False

    def tetris_limpiar_lineas(self):
        nuevo_grid = [fila for fila in self.grid if not all(fila)]
        lineas_limpias = self.alto - len(nuevo_grid)
        if lineas_limpias > 0:
            self.grid = [[0] * self.ancho for _ in range(lineas_limpias)] + nuevo_grid
            self.estado = "Linea completada"
            self.emitir_feedback('LINE')
            for _ in range(lineas_limpias):
                self.ejecutar_evento('ON_LINE_CLEAR')

    def tetris_zona_critica(self):
        if self.tipo_juego != 'TETRIS':
            return False
        limite = min(4, self.alto)
        for y in range(limite):
            for x in range(self.ancho):
                if self.grid[y][x] != 0:
                    return True
        return False

    def tetris_escanear_tablero(self):
        secuencia = []
        columnas_ocupadas = []
        for x in range(self.ancho):
            ocupada = False
            for y in range(self.alto):
                if self.grid[y][x] != 0:
                    ocupada = True
                    break
            if ocupada:
                secuencia.append((260, 35))
                columnas_ocupadas.append(x)
            else:
                secuencia.append((950, 35))
        self.scan_columnas = columnas_ocupadas
        self.scan_visual_hasta = time.time() + 0.7
        self.estado = "Escaner: " + str(len(columnas_ocupadas)) + " columnas ocupadas"
        self.emitir_feedback('SCAN', secuencia=secuencia)

    def snake_spawn_jugador(self, accion):
        coords = accion['params'][0] if accion['params'] else [self.ancho / 2, self.alto / 2]
        self.serpiente_cuerpo = [(coords[0], coords[1])]
        self.serpiente_direccion = (1, 0)
        self.estado = "Jugador listo"

    def snake_spawn_comida(self):
        intentos = 0
        while intentos < 500:
            x, y = random.randint(0, self.ancho - 1), random.randint(0, self.alto - 1)
            if (x, y) not in self.serpiente_cuerpo:
                self.posicion_comida = (x, y)
                self.estado = "Comida visible"
                return
            intentos += 1
        self.juego_terminado = True

    def snake_mover_jugador(self):
        if not self.serpiente_cuerpo:
            return
        cabeza_x, cabeza_y = self.serpiente_cuerpo[0]
        dir_x, dir_y = self.serpiente_direccion
        nueva_cabeza = (cabeza_x + dir_x, cabeza_y + dir_y)

        if not (0 <= nueva_cabeza[0] < self.ancho and 0 <= nueva_cabeza[1] < self.alto):
            self.ejecutar_evento('ON_COLLISION_WALL')
            return

        if nueva_cabeza in self.serpiente_cuerpo[:-1]:
            self.ejecutar_evento('ON_COLLISION_SELF')
            return

        self.serpiente_cuerpo.insert(0, nueva_cabeza)
        comio = nueva_cabeza == self.posicion_comida

        if comio:
            self.estado = "Comida tomada"
            self.emitir_feedback('FOOD')
            self.ejecutar_evento('ON_EAT_FOOD')

        if self.crecimiento_pendiente > 0:
            self.crecimiento_pendiente -= 1
        else:
            self.serpiente_cuerpo.pop()

    def snake_cambiar_direccion(self, direccion):
        direccion_actual = self.serpiente_direccion
        nueva = direccion_actual
        if direccion == 'UP' and direccion_actual[1] != 1:
            nueva = (0, -1)
        elif direccion == 'DOWN' and direccion_actual[1] != -1:
            nueva = (0, 1)
        elif direccion == 'LEFT' and direccion_actual[0] != 1:
            nueva = (-1, 0)
        elif direccion == 'RIGHT' and direccion_actual[0] != -1:
            nueva = (1, 0)

        if nueva != direccion_actual:
            self.serpiente_direccion = nueva
            self.estado = "Giro valido: " + direccion
            self.emitir_feedback('KEY')
        else:
            self.estado = "Giro bloqueado"
            self.emitir_feedback('BLOCKED')

    def snake_crecer(self, accion=None):
        cantidad = 1
        if accion and accion.get('params'):
            cantidad = int(accion['params'][0])
        self.crecimiento_pendiente += cantidad

    def snake_riesgo_colision(self):
        if self.tipo_juego != 'SNAKE' or not self.serpiente_cuerpo:
            return False
        cabeza_x, cabeza_y = self.serpiente_cuerpo[0]
        dir_x, dir_y = self.serpiente_direccion
        siguiente = (cabeza_x + dir_x, cabeza_y + dir_y)
        if not (0 <= siguiente[0] < self.ancho and 0 <= siguiente[1] < self.alto):
            return True
        if siguiente in self.serpiente_cuerpo[:-1]:
            return True
        if siguiente[0] in [0, self.ancho - 1] or siguiente[1] in [0, self.alto - 1]:
            return True
        return False

    def distancia_manhattan_comida(self):
        if not self.serpiente_cuerpo or not self.posicion_comida:
            return None
        cabeza_x, cabeza_y = self.serpiente_cuerpo[0]
        comida_x, comida_y = self.posicion_comida
        return abs(cabeza_x - comida_x) + abs(cabeza_y - comida_y)

    def emitir_sonar_snake(self):
        if not self.proximity_audio or not self.audio_feedback or winsound is None:
            return
        distancia = self.distancia_manhattan_comida()
        if distancia is None:
            return

        ahora = time.time()
        if self.snake_riesgo_colision():
            if ahora - self.ultimo_sonar >= 0.25:
                self.ultimo_sonar = ahora
                self.emitir_feedback('CRITICAL')
            return

        if distancia < 3:
            intervalo = 0.25
            base = 1500
        elif distancia < 7:
            intervalo = 0.55
            base = 850
        else:
            intervalo = 0.95
            base = 430

        if ahora - self.ultimo_sonar < intervalo:
            return
        self.ultimo_sonar = ahora

        cabeza_x, cabeza_y = self.serpiente_cuerpo[0]
        comida_x, comida_y = self.posicion_comida
        if comida_x < cabeza_x:
            frecuencia = max(300, base - 250)
        elif comida_x > cabeza_x:
            frecuencia = min(1200, base + 250)
        else:
            frecuencia = base
        self.emitir_feedback('SONAR', frecuencia, 70)


try:
    basestring
except NameError:
    basestring = str


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python runtime.py <archivo_juego.json>")
        sys.exit(1)

    archivo_juego = sys.argv[1]
    try:
        with open(archivo_juego, 'r') as f:
            datos_juego = json.load(f)
    except IOError:
        print("Error: No se pudo encontrar el archivo " + archivo_juego)
        sys.exit(1)

    juego = Juego(datos_juego)
    juego.run()
