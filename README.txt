=============================================================
          PROYECTO: BrickScript UX - Juegos Retro Inclusivos
=============================================================

BrickScript permite crear juegos tipo "Brick Game" con archivos .brick.
Esta entrega conserva Tetris y Snake originales, y agrega remakes
inclusivos con mayor contraste, patrones, audio simple, mensajes de estado,
pausa, reinicio y ritmo ajustable desde el menu de pausa.

El proyecto esta pensado para Windows con Python 2.7 y Tkinter. No requiere
librerias externas.


-------------------------------------------------------------
1. ESTRUCTURA ESPERADA
-------------------------------------------------------------

Mantener la carpeta asi:

    Game\
    |
    +--- compiler.py
    +--- runtime.py
    +--- jugar.bat
    +--- README.txt
    +--- INSTALL.txt
    |
    +--- games\
    |    +--- tetris.brick
    |    +--- snake.brick
    |    +--- tetris_remake.brick
    |    +--- snake_remake.brick
    |    \--- archivos .json generados al compilar
    |
    \--- gramaticas bnf\
         +--- tetris.bnf
         +--- snake.bnf


-------------------------------------------------------------
2. COMO EJECUTAR
-------------------------------------------------------------

Opcion mas sencilla:

1. Descomprimir el ZIP.
2. Abrir la carpeta Game.
3. Hacer doble clic en jugar.bat.
4. Escribir el nombre del juego y pulsar Enter.

Juegos disponibles:

       tetris
       snake
       tetris_remake
       snake_remake

Opcion por consola:

1. Abrir cmd.exe.

2. Entrar a la carpeta Game donde se descomprimio el proyecto:

       cd ruta_donde_descomprimiste\Game

3. Ejecutar el juego sin escribir la extension .brick:

       jugar.bat tetris
       jugar.bat snake
       jugar.bat tetris_remake
       jugar.bat snake_remake

En PowerShell usar:

       .\jugar.bat tetris_remake

El script compila el .brick a .json y luego abre el runtime grafico.
No hace falta editar rutas locales: jugar.bat detecta automaticamente la
carpeta donde esta guardado.


-------------------------------------------------------------
3. CONTROLES DEL RUNTIME
-------------------------------------------------------------

Todos los juegos:

    Flechas  mover o cambiar direccion
    P        pausar / continuar
    +        aumentar velocidad cuando el juego esta pausado
    -        reducir velocidad cuando el juego esta pausado
    R        reiniciar
    Q        salir

Tetris:

    Flecha arriba   rotar pieza
    Espacio         escaner de tablero

En los remakes aparece un tutorial inicial. Pulsa Espacio o una flecha para
empezar.


-------------------------------------------------------------
4. DIFERENCIA ENTRE ORIGINALES Y REMAKES
-------------------------------------------------------------

Versiones originales:

* Mantienen la sintaxis base.
* No usan etiquetas UX.
* Sirven para comprobar retrocompatibilidad.

Versiones remake:

* Usan alto contraste y texto mas grande.
* Dibujan patrones internos y bordes gruesos.
* Permiten definir forma, color y textura por componente.
* Reducen el ritmo con TICK_MULTIPLIER.
* Muestran estado, controles, ritmo y alertas de peligro.
* Incluyen pausa, cambio de velocidad desde pausa, reinicio y tutorial inicial.
* Usan audio simple con winsound cuando Windows lo permite.


-------------------------------------------------------------
5. ETIQUETAS UX SIMPLES
-------------------------------------------------------------

Estas etiquetas se escriben despues de GAME_GRID y antes de DEFINE SHAPE.
Si no se usan, el juego mantiene los valores originales.

    COLOR_CONTRAST HIGH
    PATTERN_TYPE STRIPES
    TICK_MULTIPLIER 2
    CELL_SIZE 30
    AUDIO_FEEDBACK ON
    FREQ_SCALE 900
    TEXT_SIZE 15
    DANGER_ALERT ON

Para Snake tambien puede usarse:

    PROXIMITY_AUDIO ON

Para Tetris tambien puede usarse:

    BOARD_SCANNER ON


-------------------------------------------------------------
6. BLOQUE ACCESSIBILITY
-------------------------------------------------------------

El bloque ACCESSIBILITY permite agrupar opciones de accesibilidad:

    ACCESSIBILITY
      AUDIO_FEEDBACK = ON
      FREQ_SCALE = 900 HZ
      HIGH_CONTRAST = ON
      RENDER_MODE = PATTERN
    END

HIGH_CONTRAST activa la paleta de alto contraste.
RENDER_MODE = PATTERN permite usar texturas internas.
FREQ_SCALE define la frecuencia base de las senales auditivas.


-------------------------------------------------------------
7. ESTILOS POR COMPONENTE
-------------------------------------------------------------

COMPONENT permite definir color, forma y textura desde el .brick.

El compilador valida el contraste de los colores declarados en COMPONENT.
Si un color no alcanza una relacion minima de 3.0:1 sobre el fondo del
juego, la compilacion se detiene y muestra una sugerencia de correccion.
Esto evita crear remakes que dependan de colores dificiles de percibir.

Ejemplo en Snake:

    COMPONENT SNAKE_HEAD { color: YELLOW, forma: CIRCLE, textura: DOTS }
    COMPONENT SNAKE_BODY { color: CYAN, forma: SQUARE, textura: SOLID }
    COMPONENT FOOD { color: WHITE, forma: CROSS, textura: SOLID }

Ejemplo en Tetris:

    COMPONENT I_PIECE { color: CYAN, forma: SQUARE, textura: STRIPES }
    COMPONENT O_PIECE { color: YELLOW, forma: SQUARE, textura: GRID }
    COMPONENT S_PIECE { color: GREEN, forma: SQUARE, textura: DOTS }

Formas disponibles:

    SQUARE, CIRCLE, TRIANGLE, CROSS

Texturas disponibles:

    SOLID, STRIPES, DOTS, GRID


-------------------------------------------------------------
8. FUNCIONES INCLUSIVAS POR JUEGO
-------------------------------------------------------------

Snake remake:

* La cabeza se dibuja como circulo con patron.
* El cuerpo se dibuja como cuadrados lisos.
* La comida se dibuja como cruz de alto contraste dentro de una forma circular.
* El borde rojo avisa riesgo cercano.
* El ritmo baja cuando la colision se aproxima.
* El sonar usa distancia Manhattan entre cabeza y comida.
* Si la comida esta a la izquierda, el tono baja. Si esta a la derecha,
  el tono sube. winsound no permite paneo estereo real sin librerias extra.

Tetris remake:

* Cada tetromino tiene color y patron propio.
* Los bloques tienen borde de separacion de alto contraste.
* La zona superior se marca como critica si la pila llega demasiado alto.
* El ritmo baja en zona critica para dar mas tiempo de reaccion.
* Si un movimiento o rotacion no es valido, aparece una advertencia roja
  temporal en el tablero. Se usa una senal estatica breve en vez de un flash
  repetido para evitar destellos innecesarios.
* Cada pieza emite una nota al aparecer.
* El tono de caida cambia segun la altura.
* Espacio activa un escaner: tono limpio para columnas vacias y tono grave
  para columnas ocupadas.


-------------------------------------------------------------
9. COMO CREAR UNA NUEVA VARIANTE
-------------------------------------------------------------

1. Copiar un archivo existente dentro de games.

       copy games\snake_remake.brick games\snake_lento.brick

2. Cambiar las etiquetas UX.

       TICK_MULTIPLIER 4
       CELL_SIZE 32
       PATTERN_TYPE GRID

3. Ajustar componentes si hace falta.

       COMPONENT FOOD { color: YELLOW, forma: CROSS, textura: SOLID }

4. Ejecutar la nueva variante.

       jugar.bat snake_lento

5. Si falla la compilacion, revisar:

* GAME_TYPE y GAME_GRID.
* Que cada bloque DEFINE SHAPE termine en END.
* Que cada evento ON termine en END.
* Que ACCESSIBILITY tambien cierre con END.


-------------------------------------------------------------
10. NOTAS DE RETROCOMPATIBILIDAD
-------------------------------------------------------------

Los archivos tetris.brick y snake.brick originales siguen funcionando porque
las etiquetas UX son opcionales. El compilador solo agrega configuracion nueva
cuando el .brick la declara.

Para comprobarlo, ejecutar:

    jugar.bat tetris
    jugar.bat snake
    jugar.bat tetris_remake
    jugar.bat snake_remake
