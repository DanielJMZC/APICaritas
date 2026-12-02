"""API unificada: configuración compartida y secciones de cada integrante."""
import os
import logging
import json
import datetime
from functools import wraps
from flask import Flask, jsonify, make_response, request, send_file, current_app, g
from flasgger import Swagger
from werkzeug.exceptions import HTTPException
import jwt
import mssql_functions as MSSql

app = Flask(__name__)
TOKENS_SECRET_KEY = os.environ.get('NUTRIOLOGO_JWT_SECRET', '')
ADMIN_ROLE = os.environ.get('ADMIN_ROLE', 'Administrador')
mssql_params = {
    'DB_HOST': os.environ.get('DB_HOST', '10.14.255.50'),
    'DB_NAME': os.environ.get('DB_NAME', 'database'),
    'DB_USER': os.environ.get('DB_USER', 'SA'),
    'DB_PASSWORD': os.environ.get('DB_PASSWORD', ''),
}

# Un solo token para todas las secciones.
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('x-access-token')
        if not token:
            return jsonify(message='Token es requerido'), 401
        if not TOKENS_SECRET_KEY:
            return jsonify(message='Falta configurar la llave del token'), 500
        try:
            data = jwt.decode(token, TOKENS_SECRET_KEY, algorithms=['HS256'],
                              options={'require': ['exp', 'idNutriologo', 'rol']})
            current_user = data['idNutriologo']
            if type(current_user) is not int or current_user < 1 or not isinstance(data['rol'], str) or not data['rol'].strip():
                raise jwt.InvalidTokenError('Token inválido')
            g.rol = data['rol']
        except jwt.ExpiredSignatureError:
            return jsonify(message='El token ha expirado'), 401
        except jwt.InvalidTokenError:
            return jsonify(message='Token inválido'), 401
        return f(current_user, *args, **kwargs)
    return decorated

# Se utiliza solo cuando una ruta necesita un rol específico.
def role_required(required_role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if g.rol.casefold() != required_role.casefold():
                return jsonify(message='No tienes permiso para acceder a este recurso'), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


# ======================= DANIEL =======================

# Connect to mssql dB from start


#Decorator for JWT protection



#Add decorator
@app.route("/hello")
@token_required
def hello(current_user):
    return f"¡Hola, {current_user}! Shakira rocks!\n"

@app.route('/admin', methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def admin_endpoint(current_user):
    return f"Hi, {current_user}! Welcome to this admin endpoint.\n"

@app.route('/user', methods=['GET'])
@token_required
def user_endpoint(current_user):
    return f"Hi, {current_user}! Welcome to this user endpoint.\n"


@app.route("/api/configuracionUsuario", methods=['POST'])
@token_required
def post_configuracion(current_user):
    data = request.json
    
    try:
        style_json_string = json.dumps(data.get("styleOverrides", {}))
        
        payload = {
            "styleOverrides": style_json_string,
            "imageOverrides": data.get("imageOverrides", ""),
            "idVariante": data.get("idVariante"),
            "idCuestionario": data.get("idCuestionario"),
            "idNutriologo": data.get("idNutriologo")
        }
        
        existing = MSSql.sql_read_where(
            'ConfiguracionPregunta',
            {
                "idCuestionario": payload["idCuestionario"],
                "idNutriologo": payload["idNutriologo"]
            }
        )
        
        if existing:
            idConfiguracion = existing[0]["idConfiguracion"]
            
            MSSql.sql_update_where('ConfiguracionPregunta', payload, {"idConfiguracion": idConfiguracion})

            status = 200
        else: 

            idConfiguracion = MSSql.sql_insert_row_into('ConfiguracionPregunta', payload)
            status = 201
            
        response_data = {
                "idConfiguracion": int(idConfiguracion),
                "styleOverrides": data.get("styleOverrides", {}),
                "imageOverrides": payload["imageOverrides"],
                "idVariante": payload["idVariante"],
                "idCuestionario": payload["idCuestionario"],
                "idNutriologo": payload["idNutriologo"]
            }
        
        return make_response(jsonify(response_data), status)
    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
        
@app.route("/api/user/<int:idUsuario>/configuracionPregunta/<int:idCuestionario>", methods=['GET'])
@token_required
def get_configuracion(current_user, idUsuario, idCuestionario):
    try:
        existing = MSSql.sql_read_where(
            'ConfiguracionPregunta',
            {
                "idCuestionario": idCuestionario,
                "idNutriologo": idUsuario
            }
        )
        
        if not existing:
            return make_response(jsonify({'error': 'Configuracion no encontrada'}), 404)
        
        config = existing[0]
        
        try:
            style_json = json.loads(config.get("styleOverrides", "{}"))
        except Exception:
            style_json = {}
            
        response_data = {
            "idConfiguracion": int(config["idConfiguracion"]),
            "styleOverrides": style_json,
            "imageOverrides": config.get("imageOverrides", ""),
            "idVariante": config.get("idVariante"),
            "idCuestionario": int(config["idCuestionario"]),
            "idNutriologo": int(config["idNutriologo"]) 
        }
        return make_response(jsonify(response_data), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
    
@app.route("/api/templates")
@token_required
def get_templates(current_user):
    try:
        templates = MSSql.sql_read_all('TemplateVariante')
        return make_response(jsonify(templates))
    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)

@app.route("/api/cuestionarios/<int:idCuestionario>/preguntas/random")
@token_required
def get_random_question(current_user, idCuestionario):
    try:
        preguntas = MSSql.sql_read_where('Pregunta', {"idCuestionario": idCuestionario})
        
        if not preguntas:
            return jsonify({"error": "No se encontraron preguntas para este cuestionario"}), 404
        
        return jsonify(preguntas[0]), 200
    except Exception as e:
        return jsonify({"error": "Error interno del servidor", "details": str(e)}), 500
    
@app.route("/api/preguntas/<int:idPregunta>/respuestas")
@token_required
def get_answers(current_user, idPregunta):
    try:
        answers = MSSql.sql_read_where('Respuesta', {"idPregunta": idPregunta})
        
        if not answers:
             return jsonify({"error": "No se encontraron respuestas para esta pregunta"}), 404
            
        return jsonify(answers), 200
    except Exception as e:
        return jsonify({"error": "Error interno del servidor", "details": str(e)}), 500

@app.route("/api/candidatos/resumenes", methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def get_candidatos_resumenes(current_user):
    try:
        query = """
            SELECT
                c.idCandidato,
                r.idResumen,
                c.nombre,
                c.telefono,
                c.estatus,
                z.Municipio,
                z.Colonia,
                n.nombre AS nombreNutriologo,
                r.puntajeFinal,
                r.fechaResumen
            FROM Candidato c
            JOIN Resumen r
                ON c.idCandidato = r.idCandidato
            LEFT JOIN Zona z
                ON c.idZona = z.idZona
            JOIN Nutriologo n
                ON c.idNutriologo = n.idNutriologo
        """

        candidatos = MSSql.sql_read_query(query)

        for candidato in candidatos:
            candidato["fechaResumen"] = candidato["fechaResumen"].isoformat()

        return make_response(jsonify(candidatos), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)      

@app.route("/api/resumenes/<int:idResumen>/respuestas", methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def get_respuestas_resumen(current_user, idResumen):
    try:
        query = """
            SELECT
                p.idPregunta,
                p.numeroPregunta,
                p.textoPreg,
                r.textoRespuesta,
                r.letraRespuesta,
                r.valorPuntaje
            FROM RespuestasCandidato rc
            JOIN Respuesta r
                ON rc.idRespuesta = r.idRespuesta
            JOIN Pregunta p
                ON r.idPregunta = p.idPregunta
            WHERE rc.idResumen = %s
            ORDER BY TRY_CAST(p.numeroPregunta AS INT)
        """

        respuestas = MSSql.sql_read_query(query, (idResumen,))

        return make_response(jsonify(respuestas), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)

@app.route("/api/candidatos/<int:idCandidato>/notas", methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def get_notas_candidato(current_user, idCandidato):
    try:
        query = """
            SELECT
                na.idNota,
                na.idCandidato,
                n.nombre AS nombreAdministrador,
                na.textoNota,
                CONVERT(VARCHAR(19), na.fechaNota, 126) AS fechaNota
            FROM NotaAdministrativa na
            JOIN Nutriologo n
                ON na.idNutriologo = n.idNutriologo
            WHERE na.idCandidato = %s
            ORDER BY na.fechaNota DESC
        """

        notas = MSSql.sql_read_query(query, (idCandidato,))

        return make_response(jsonify(notas), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
    
@app.route("/api/candidatos/<int:idCandidato>/notas", methods=['POST'])
@token_required
@role_required(ADMIN_ROLE)
def post_nota_candidato(current_user, idCandidato):
    try:
        data = request.json

        payload = {
            "idCandidato": idCandidato,
            "idNutriologo": data["idNutriologo"],
            "textoNota": data["textoNota"]
        }

        idNota = MSSql.sql_insert_row_into(
            'NotaAdministrativa', payload
        )

        return make_response(jsonify({"idNota": idNota}), 201)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
    
@app.route("/api/zonas", methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def get_zonas(current_user):
    try:
        zonas = MSSql.sql_read_all('Zona')

        return make_response(jsonify(zonas), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
        
@app.route("/api/nutriologos", methods=['GET'])
@token_required
@role_required(ADMIN_ROLE)
def get_nutriologos(current_user):
    try:
        nutriologos = MSSql.sql_read_where(
            'Nutriologo',
            {"idRol": 2, "activo": True}
        )

        resultado = []

        for nutriologo in nutriologos:
            resultado.append({
                "idNutriologo": nutriologo["idNutriologo"],
                "nombre": nutriologo["nombre"]
            })

        return make_response(jsonify(resultado), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
    
@app.route("/api/candidatos/<int:idCandidato>", methods=['PUT'])
@token_required
@role_required(ADMIN_ROLE)
def update_candidato(current_user, idCandidato):
    try:
        data = request.json

        d_field = {
            "nombre": data["nombre"],
            "telefono": data["telefono"],
            "idZona": data["idZona"],
            "idNutriologo": data["idNutriologo"]
        }

        d_where = {"idCandidato": idCandidato}

        MSSql.sql_update_where('Candidato', d_field, d_where)

        return make_response(jsonify({"message": "Candidato actualizado"}), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)

@app.route("/api/notas/<int:idNota>", methods=['DELETE'])
@token_required
@role_required(ADMIN_ROLE)
def delete_nota(current_user, idNota):
    try:
        d_where = {"idNota": idNota}

        MSSql.sql_delete_where('NotaAdministrativa', d_where)

        return make_response(jsonify({"message": "Nota eliminada"}), 200)

    except Exception as error:
        return make_response(jsonify({'error': str(error)}), 500)
    


# ======================= SOPHIA =======================



swagger_template = {
    "info": {
        "title": "API de Encuestas y Nutriologos",
        "description": (
            "API para consultar el dashboard de encuestas, "
            "el listado y detalle de encuestas, y las zonas "
            "asignadas a cada nutriologo."
        ),
        "version": "1.0.0"
    },
    "tags": [
        {
            "name": "Dashboard",
            "description": "Estadisticas generales de encuestas"
        },
        {
            "name": "Encuestas",
            "description": "Consulta de encuestas y sus respuestas"
        },
        {
            "name": "Nutriologos",
            "description": "Datos de nutriologos y zonas asignadas"
        }
    ]
}



logging.basicConfig(level=logging.ERROR)

def ejecutar_cambio(query, params=None):
    cnx = None
    cursor = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        cursor = cnx.cursor()
        cursor.execute(query, params or ())
        filas = cursor.rowcount
        cnx.commit()  # sin esto no se guarda
        return filas
    finally:
        if cursor:
            cursor.close()
        if cnx:
            cnx.close()

def ejecutar_consulta(query, params=None):

    cnx = None
    cursor = None

    try:
        cnx = MSSql.mssql_connect(mssql_params)
        cursor = cnx.cursor(as_dict=True)

        cursor.execute(query, params or ())
        data = cursor.fetchall()

        return data

    finally:
        if cursor:
            cursor.close()

        if cnx:
            cnx.close()


def respuesta_error(e):

    logging.exception("Error en la API")

    return jsonify({
        "error": "Error interno del servidor"
    }), 500


# =========================
# ENDPOINT 1: DASHBOARD
# =========================

@app.route('/dashboard', methods=['GET'])
@token_required
def get_dashboard(current_user):
    """
    Resumen general de encuestas
    Devuelve el total de candidatos y cuantos tienen la encuesta
    completa (10 respuestas) o pendiente, junto con sus porcentajes.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Estadisticas generales de las encuestas
        schema:
          type: object
          properties:
            totalCandidatos:
              type: integer
              description: Total de candidatos registrados
              example: 50
            encuestasCompletas:
              type: integer
              description: Candidatos con al menos un resumen de 10 respuestas
              example: 30
            encuestasPendientes:
              type: integer
              description: Candidatos sin ninguna encuesta completa
              example: 20
            porcentajeCompletas:
              type: number
              format: float
              description: Porcentaje de encuestas completas
              example: 60.0
            porcentajePendientes:
              type: number
              format: float
              description: Porcentaje de encuestas pendientes
              example: 40.0
      500:
        description: Error interno del servidor
        schema:
          type: object
          properties:
            error:
              type: string
              example: Error interno del servidor
    """

    try:

        query = """
        WITH ResumenConteo AS (
            SELECT
                r.idResumen,
                r.idCandidato,
                COUNT(rc.idRespuesta) AS totalRespuestas
            FROM Resumen r
            LEFT JOIN RespuestasCandidato rc
                ON r.idResumen = rc.idResumen
            GROUP BY r.idResumen, r.idCandidato
        ),
        CandidatosEstado AS (
            SELECT
                c.idCandidato,
                CASE
                    WHEN EXISTS (
                        SELECT 1
                        FROM ResumenConteo rc
                        WHERE rc.idCandidato = c.idCandidato
                          AND rc.totalRespuestas = 10
                    )
                    THEN 1
                    ELSE 0
                END AS completa
            FROM Candidato c
        )
        SELECT
            COUNT(*) AS totalCandidatos,
            COALESCE(SUM(completa), 0)
                AS encuestasCompletas,
            COUNT(*) - COALESCE(SUM(completa), 0)
                AS encuestasPendientes
        FROM CandidatosEstado;
        """

        data = ejecutar_consulta(query)

        total = data[0]['totalCandidatos']
        completas = data[0]['encuestasCompletas']
        pendientes = data[0]['encuestasPendientes']

        if total > 0:

            porcentaje_completas = round(
                (completas / total) * 100, 2
            )

            porcentaje_pendientes = round(
                (pendientes / total) * 100, 2
            )

        else:
            porcentaje_completas = 0
            porcentaje_pendientes = 0

        resultado = {
            "totalCandidatos": total,
            "encuestasCompletas": completas,
            "encuestasPendientes": pendientes,
            "porcentajeCompletas": porcentaje_completas,
            "porcentajePendientes": porcentaje_pendientes
        }

        return jsonify(resultado), 200

    except Exception as e:
        return respuesta_error(e)


# =========================
# ENDPOINT 2: LISTA ENCUESTAS
# =========================

@app.route('/encuestas', methods=['GET'])
@token_required
def get_encuestas(current_user):
    """
    Lista de encuestas
    Devuelve todas las encuestas (resumenes) ordenadas de la mas reciente
    a la mas antigua. Una encuesta esta "Completa" cuando tiene 10
    respuestas; de lo contrario esta "Pendiente".
    ---
    tags:
      - Encuestas
    responses:
      200:
        description: Lista de encuestas
        schema:
          type: array
          items:
            type: object
            properties:
              idResumen:
                type: integer
                description: Identificador de la encuesta
                example: 12
              idCandidato:
                type: integer
                description: Identificador del candidato
                example: 5
              nombre:
                type: string
                description: Nombre del candidato
                example: Juan Perez
              fechaResumen:
                type: string
                description: Fecha de la encuesta (YYYY-MM-DD HH:MM:SS)
                example: "2026-11-28 14:30:00"
              totalRespuestas:
                type: integer
                description: Numero de respuestas registradas
                example: 10
              estado:
                type: string
                enum: [Completa, Pendiente]
                example: Completa
      500:
        description: Error interno del servidor
        schema:
          type: object
          properties:
            error:
              type: string
              example: Error interno del servidor
    """

    try:

        query = """
        SELECT
            r.idResumen,
            c.idCandidato,
            c.nombre,
            CONVERT(VARCHAR(19), r.fechaResumen, 120)
                AS fechaResumen,
            COUNT(rc.idRespuesta) AS totalRespuestas,
            CASE
                WHEN COUNT(rc.idRespuesta) = 10
                    THEN 'Completa'
                ELSE 'Pendiente'
            END AS estado
        FROM Resumen r
        INNER JOIN Candidato c
            ON r.idCandidato = c.idCandidato
        LEFT JOIN RespuestasCandidato rc
            ON r.idResumen = rc.idResumen
        GROUP BY
            r.idResumen,
            c.idCandidato,
            c.nombre,
            r.fechaResumen
        ORDER BY r.fechaResumen DESC;
        """

        data = ejecutar_consulta(query)

        return jsonify(data), 200

    except Exception as e:
        return respuesta_error(e)


# =========================
# ENDPOINT 3: DETALLE ENCUESTA
# =========================

@app.route('/encuestas/<int:id_resumen>', methods=['GET'])
@token_required
def get_detalle_encuesta(current_user, id_resumen):
    """
    Detalle de una encuesta
    Devuelve cada pregunta de la encuesta con la respuesta elegida por
    el candidato, ordenadas por numero de pregunta.
    ---
    tags:
      - Encuestas
    parameters:
      - name: id_resumen
        in: path
        type: integer
        required: true
        description: Identificador de la encuesta (idResumen)
        example: 12
    responses:
      200:
        description: Preguntas y respuestas de la encuesta
        schema:
          type: array
          items:
            type: object
            properties:
              nombre:
                type: string
                description: Nombre del candidato
                example: Juan Perez
              fechaResumen:
                type: string
                description: Fecha de la encuesta (YYYY-MM-DD HH:MM:SS)
                example: "2026-11-28 14:30:00"
              id:
                type: string
                description: Numero de la pregunta
                example: "1"
              textoPreg:
                type: string
                description: Texto de la pregunta
                example: Cuantas comidas realiza al dia?
              letraRespuesta:
                type: string
                description: Letra de la respuesta elegida
                example: B
              textoRespuesta:
                type: string
                description: Texto de la respuesta elegida
                example: Tres comidas
      500:
        description: Error interno del servidor
        schema:
          type: object
          properties:
            error:
              type: string
              example: Error interno del servidor
    """

    try:

        query = """
        SELECT
            c.nombre,
            CONVERT(VARCHAR(19), r.fechaResumen, 120)
                AS fechaResumen,
            p.numeroPregunta AS id,
            p.textoPreg,
            resp.letraRespuesta,
            resp.textoRespuesta
        FROM Resumen r
        INNER JOIN Candidato c
            ON r.idCandidato = c.idCandidato
        INNER JOIN RespuestasCandidato rc
            ON r.idResumen = rc.idResumen
        INNER JOIN Respuesta resp
            ON rc.idRespuesta = resp.idRespuesta
        INNER JOIN Pregunta p
            ON resp.idPregunta = p.idPregunta
        WHERE r.idResumen = %s
        ORDER BY p.numeroPregunta ASC;
        """

        data = ejecutar_consulta(query, (id_resumen,))

        return jsonify(data), 200

    except Exception as e:
        return respuesta_error(e)

# =========================
# ENDPOINT 4: NUTRIOLOGO Y SUS ZONAS
# =========================

@app.route('/nutriologos/<int:id_nutriologo>/zonas', methods=['GET'])
@token_required
def get_nutriologo_zonas(current_user, id_nutriologo):
    """
    Nutriologo y sus zonas asignadas
    Devuelve el nombre, correo y rol del nutriologo junto con todas las
    zonas que tiene asignadas. Si no tiene zonas, "zonas" es una lista vacia.
    ---
    tags:
      - Nutriologos
    parameters:
      - name: id_nutriologo
        in: path
        type: integer
        required: true
        description: Identificador del nutriologo (idNutriologo)
        example: 1
    responses:
      200:
        description: Datos del nutriologo con sus zonas
        schema:
          type: object
          properties:
            nombre:
              type: string
              description: Nombre del nutriologo
              example: Maria Lopez
            correo:
              type: string
              description: Correo del nutriologo
              example: maria@correo.com
            rol:
              type: string
              description: Rol del nutriologo
              example: Administrador
            zonas:
              type: array
              items:
                type: object
                properties:
                  idZona:
                    type: integer
                    example: 1
                  municipio:
                    type: string
                    example: Monterrey
                  colonia:
                    type: string
                    example: Centro
                  latitud:
                    type: number
                    format: float
                    nullable: true
                    example: 25.686614
                  longitud:
                    type: number
                    format: float
                    nullable: true
                    example: -100.316113
      404:
        description: Nutriologo no encontrado
        schema:
          type: object
          properties:
            error:
              type: string
              example: Nutriologo no encontrado
      500:
        description: Error interno del servidor
        schema:
          type: object
          properties:
            error:
              type: string
              example: Error interno del servidor
    """

    try:

        query = """
        SELECT
            n.nombre AS nombreNutriologo,
            n.correo,
            rol.nombre AS rol,
            z.idZona,
            z.Municipio,
            z.Colonia,
            z.latitud,
            z.longitud
        FROM Nutriologo n
        INNER JOIN Rol rol
            ON n.idRol = rol.idRol
        LEFT JOIN ZonaAsignadaNutriologo zan
            ON n.idNutriologo = zan.idNutriologo
        LEFT JOIN Zona z
            ON zan.idZona = z.idZona
        WHERE n.idNutriologo = %s
        ORDER BY z.Municipio, z.Colonia;
        """

        data = ejecutar_consulta(query, (id_nutriologo,))

        if not data:
            return jsonify({"error": "Nutriologo no encontrado"}), 404

        zonas = []

        for fila in data:
            if fila['idZona'] is not None:
                zonas.append({
                    "idZona": fila['idZona'],
                    "municipio": fila['Municipio'],
                    "colonia": fila['Colonia'],
                    "latitud": float(fila['latitud'])
                        if fila['latitud'] is not None else None,
                    "longitud": float(fila['longitud'])
                        if fila['longitud'] is not None else None
                })

        resultado = {
            "nombre": data[0]['nombreNutriologo'],
            "correo": data[0]['correo'],
            "rol": data[0]['rol'],
            "zonas": zonas
        }

        return jsonify(resultado), 200

    except Exception as e:
        return respuesta_error(e)

@app.route('/nutriologos/<int:id_nutriologo>', methods=['PUT'])
@token_required
def put_nutriologo(current_user, id_nutriologo):
    try:
        datos = request.get_json(silent=True) or {}
        nombre = (datos.get('nombre') or '').strip()
        correo = (datos.get('correo') or '').strip()

        if not nombre or not correo:
            return jsonify({"error": "nombre y correo son obligatorios"}), 400

        filas = ejecutar_cambio(
            "UPDATE Nutriologo SET nombre = %s, correo = %s WHERE idNutriologo = %s",
            (nombre, correo, id_nutriologo)
        )

        if filas == 0:
            return jsonify({"error": "Nutriologo no encontrado"}), 404

        return jsonify({"nombre": nombre, "correo": correo}), 200

    except Exception as e:
        return respuesta_error(e)


# =========================
# EJECUCION
# =========================



# ======================= DIEGO =======================
# -*- coding: utf-8 -*-
# API del Dashboard (iPad Caritas)
# Todas las gráficas regresan una lista de {"nombre": ..., "valor": ...}
# para que se lean directo como DatoGrafica en Swift.



# ==========================================
# CONEXION A SQL SERVER
# ==========================================




# ==========================================
# AJUSTAR SEGUN SUS DATOS
# ==========================================

# Cuestionario cuyo puntajeFinal (tabla Resumen) indica la vulnerabilidad
ID_CUESTIONARIO_VULNERABILIDAD = 1

# Rangos de puntajeFinal: <= 10 Baja, <= 20 Media, > 20 Alta
LIMITE_BAJA = 39
LIMITE_MEDIA = 69

# Pregunta "¿Qué tipo de vivienda...?" (sus respuestas son Unifamiliar, Plurifamiliar, etc.)
ID_PREGUNTA_VIVIENDA = 1


# ==========================================
# DECORADOR PARA VALIDAR JWT
# ==========================================



# ==========================================
# LOGIN (igual al ejemplo)
# ==========================================

@app.route('/cuestionarios', methods=['GET'])
@token_required
def obtener_cuestionarios(current_user):
    try:
        cursor = MSSql.cnx.cursor(as_dict=True)
        cursor.execute("""
            SELECT idCuestionario, nombre, descripcion
            FROM dbo.Cuestionario
        """)
        resultados = cursor.fetchall()
        cursor.close()
        return jsonify({'cuestionarios': resultados}), 200
    except Exception as e:
        print("Error al obtener cuestionarios: {}".format(e))
        return jsonify({'message': 'Error al consultar los cuestionarios'}), 500


@app.route('/login', methods=['POST'])
def login():

    auth = request.get_json(silent=True)

    if not auth or not auth.get('correo') or not auth.get('contra'):
        return jsonify({
            'message': 'Se requiere correo y contraseña'
        }), 400

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        cursor.execute("""
            SELECT n.idNutriologo, n.nombre, n.correo, n.activo, r.nombre AS rol
            FROM dbo.Nutriologo n
            JOIN dbo.Rol r ON n.idRol = r.idRol
            WHERE n.correo = %s
            AND n.contra = %s
        """, (auth['correo'], auth['contra']))

        nutriologo = cursor.fetchone()

        cursor.close()

        if not nutriologo:
            return jsonify({
                'message': 'Correo o contraseña incorrectos'
            }), 401

        if not nutriologo['activo']:
            return jsonify({
                'message': 'La cuenta se encuentra desactivada'
            }), 403

        utc_now = datetime.datetime.now(datetime.timezone.utc)

        token = jwt.encode(
            {
                'idNutriologo': nutriologo['idNutriologo'],
                'rol': nutriologo['rol'],
                'correo': nutriologo['correo'],
                'exp': utc_now + datetime.timedelta(hours=12)
            },
            TOKENS_SECRET_KEY,
            algorithm='HS256'
        )

        return jsonify({
            'message': 'Inicio de sesion exitoso',
            'token': token,
            'nutriologo': {
                'idNutriologo': nutriologo['idNutriologo'],
                'nombre': nutriologo['nombre'],
                'correo': nutriologo['correo']
            }
        }), 200

    except Exception as e:

        print("Error en login: {}".format(e))

        return jsonify({
            'message': 'Error al consultar la base de datos'
        }), 500


# ==========================================
# DASHBOARD 1: TARJETA DE PERFIL
# ==========================================

@app.route('/dashboard/perfil', methods=['GET'])
@token_required
def dashboard_perfil(current_user):

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        cursor.execute("""
            SELECT
                n.nombre,
                r.nombre AS rol,
                (SELECT COUNT(*) FROM dbo.Candidato c
                 WHERE c.idNutriologo = n.idNutriologo) AS personas,
                (SELECT COUNT(*) FROM dbo.ZonaAsignadaNutriologo za
                 WHERE za.idNutriologo = n.idNutriologo) AS zonas
            FROM dbo.Nutriologo n
            JOIN dbo.Rol r ON r.idRol = n.idRol
            WHERE n.idNutriologo = %s
        """, (current_user,))

        perfil = cursor.fetchone()

        cursor.execute("""
            SELECT DISTINCT z.Municipio
            FROM dbo.ZonaAsignadaNutriologo za
            JOIN dbo.Zona z ON z.idZona = za.idZona
            WHERE za.idNutriologo = %s
        """, (current_user,))

        municipios = cursor.fetchall()

        cursor.close()

        if not perfil:
            return jsonify({
                'message': 'Nutriologo no encontrado'
            }), 404

        perfil['area'] = ', '.join(m['Municipio'] for m in municipios)

        return jsonify(perfil), 200

    except Exception as e:

        print("Error en perfil: {}".format(e))

        return jsonify({
            'message': 'Error al consultar el perfil'
        }), 500


# ==========================================
# DASHBOARD 2: Vulnerabilidad
# ==========================================

@app.route('/dashboard/vulnerabilidad', methods=['GET'])
@token_required
def dashboard_vulnerabilidad(current_user):

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        cursor.execute("""
            SELECT nivel AS nombre, COUNT(*) AS valor
            FROM (
                SELECT
                    CASE
                        WHEN r.puntajeFinal <= %s THEN 'Baja'
                        WHEN r.puntajeFinal <= %s THEN 'Media'
                        ELSE 'Alta'
                    END AS nivel
                FROM dbo.Resumen r
                JOIN dbo.Candidato c ON c.idCandidato = r.idCandidato
                WHERE c.idNutriologo = %s
                AND r.idCuestionario = %s
                AND r.puntajeFinal IS NOT NULL
            ) t
            GROUP BY nivel
        """, (LIMITE_BAJA, LIMITE_MEDIA, current_user, ID_CUESTIONARIO_VULNERABILIDAD))

        conteos = {fila['nombre']: fila['valor'] for fila in cursor.fetchall()}

        cursor.close()

        # Siempre regresa las 3 barras en orden, aunque alguna sea 0
        datos = [
            {'nombre': nivel, 'valor': conteos.get(nivel, 0)}
            for nivel in ['Baja', 'Media', 'Alta']
        ]

        return jsonify({
            'datos': datos
        }), 200

    except Exception as e:

        print("Error en vulnerabilidad: {}".format(e))

        return jsonify({
            'message': 'Error al consultar la vulnerabilidad'
        }), 500


# ==========================================
# DASHBOARD 3: TIPOS DE VIVIENDA
# ==========================================
ID_PREGUNTA_AGUA = 5
@app.route('/dashboard/vivienda', methods=['GET'])
@token_required
def dashboard_vivienda(current_user):
    try:
        cursor = MSSql.cnx.cursor(as_dict=True)
        cursor.execute("""
            SELECT
                resp.textoRespuesta AS nombre,
                COUNT(*) AS valor
            FROM dbo.RespuestasCandidato rc
            JOIN dbo.Respuesta resp ON resp.idRespuesta = rc.idRespuesta
            JOIN dbo.Resumen r ON r.idResumen = rc.idResumen
            JOIN dbo.Candidato c ON c.idCandidato = r.idCandidato
            WHERE c.idNutriologo = %s
            AND resp.idPregunta = %s
            GROUP BY resp.textoRespuesta
            ORDER BY valor DESC
        """, (current_user, ID_PREGUNTA_AGUA))
        datos = cursor.fetchall()
        cursor.close()
        return jsonify({'datos': datos}), 200
    except Exception as e:
        print("Error en agua: {}".format(e))
        return jsonify({'message': 'Error al consultar el abasto de agua', 'detalle': str(e)}), 500

# ==========================================
# DASHBOARD 4: PERSONAS POR ZONA (barras horizontales)
# ==========================================

@app.route('/dashboard/personas-zona', methods=['GET'])
@token_required
def dashboard_personas_zona(current_user):

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        # LEFT JOIN para que también salgan las zonas asignadas con 0 personas
        cursor.execute("""
            SELECT
                z.Colonia AS nombre,
                COUNT(c.idCandidato) AS valor
            FROM dbo.ZonaAsignadaNutriologo za
            JOIN dbo.Zona z ON z.idZona = za.idZona
            LEFT JOIN dbo.Candidato c
                ON c.idZona = z.idZona
                AND c.idNutriologo = za.idNutriologo
            WHERE za.idNutriologo = %s
            GROUP BY z.idZona, z.Colonia
            ORDER BY valor DESC
        """, (current_user,))

        datos = cursor.fetchall()

        cursor.close()

        return jsonify({
            'datos': datos
        }), 200

    except Exception as e:

        print("Error en personas por zona: {}".format(e))

        return jsonify({
            'message': 'Error al consultar las personas por zona'
        }), 500


# ==========================================
# DASHBOARD 5: MAPA DE CALOR (personas por municipio)
# ==========================================

@app.route('/dashboard/mapa-calor', methods=['GET'])
@token_required
def dashboard_mapa_calor(current_user):

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        # Zona.Municipio debe escribirse igual que NOMGEO del geojson
        # (ej. "General Escobedo", no "Escobedo")
        cursor.execute("""
            SELECT
                z.Municipio AS nombre,
                COUNT(c.idCandidato) AS valor
            FROM dbo.ZonaAsignadaNutriologo za
            JOIN dbo.Zona z ON z.idZona = za.idZona
            LEFT JOIN dbo.Candidato c
                ON c.idZona = z.idZona
                AND c.idNutriologo = za.idNutriologo
            WHERE za.idNutriologo = %s
            GROUP BY z.Municipio
            ORDER BY valor DESC
        """, (current_user,))

        datos = cursor.fetchall()

        cursor.close()

        return jsonify({
            'datos': datos
        }), 200

    except Exception as e:

        print("Error en mapa de calor: {}".format(e))

        return jsonify({
            'message': 'Error al consultar el mapa de calor'
        }), 500


# ==========================================
# DASHBOARD 6: ZONAS ASIGNADAS
# ==========================================

@app.route('/dashboard/zonas', methods=['GET'])
@token_required
def dashboard_zonas(current_user):

    try:

        cursor = MSSql.cnx.cursor(as_dict=True)

        cursor.execute("""
            SELECT
                z.idZona,
                z.Municipio AS municipio,
                z.Colonia AS colonia,
                CAST(z.latitud AS float) AS latitud,
                CAST(z.longitud AS float) AS longitud
            FROM dbo.ZonaAsignadaNutriologo za
            JOIN dbo.Zona z ON z.idZona = za.idZona
            WHERE za.idNutriologo = %s
            ORDER BY z.Municipio, z.Colonia
        """, (current_user,))

        zonas = cursor.fetchall()

        cursor.close()

        return jsonify({
            'zonas': zonas
        }), 200

    except Exception as e:

        print("Error en zonas: {}".format(e))

        return jsonify({
            'message': 'Error al consultar las zonas'
        }), 500


# ==========================================
# EJECUTAR SERVIDOR
# ==========================================



# ======================= SEBAS =======================



@app.errorhandler(HTTPException)
def http_error(error):
    return jsonify(message=error.description), error.code





'''
Endpoints de aplicación móvil 
'''

@app.route('/survey/<int:survey_id>', methods=['GET'])
@token_required
def get_survey(current_user, survey_id):
    """Obtener preguntas y respuestas del cuestionario
    ---
    parameters:
      - name: survey_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Lista de preguntas con sus respuestas y puntajes
      404:
        description: Cuestionario no encontrado
    """
    if not 1 <= survey_id <= 2147483647:
        return jsonify(message='survey_id debe ser un entero positivo válido'), 400
    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('SELECT idCuestionario FROM dbo.Cuestionario WHERE idCuestionario=%s', (survey_id,))
            if cursor.fetchone() is None:
                return jsonify(message='Cuestionario no encontrado'), 404
            cursor.execute('''SELECT p.idPregunta, p.textoPreg, r.idRespuesta,
                              r.textoRespuesta, r.valorPuntaje
                              FROM dbo.Pregunta p LEFT JOIN dbo.Respuesta r ON p.idPregunta=r.idPregunta
                              WHERE p.idCuestionario=%s ORDER BY p.idPregunta, r.idRespuesta''', (survey_id,))
            preguntas = {}
            for row in cursor.fetchall():
                id_pregunta = row['idPregunta']
                if id_pregunta not in preguntas:
                    preguntas[id_pregunta] = {'idPregunta': id_pregunta,
                                             'textoPreg': row['textoPreg'], 'respuestas': []}
                if row['idRespuesta'] is not None:
                    preguntas[id_pregunta]['respuestas'].append({
                        'idRespuesta': row['idRespuesta'],
                        'textoRespuesta': row['textoRespuesta'],
                        'valorPuntaje': row['valorPuntaje']})
        return jsonify(list(preguntas.values()))
    except Exception:
        current_app.logger.exception('Error al consultar cuestionario')
        return jsonify(message='Error al consultar cuestionario'), 500
    finally:
        if cnx is not None:
            cnx.close()


@app.route('/candidate', methods=['POST'])
@token_required
def create_candidate(current_user):
    """Crear candidato
    ---
    parameters:
      - name: candidato
        in: body
        required: true
        schema:
          type: object
          required: [nombre, idNutriologo]
          properties:
            nombre:
              type: string
            telefono:
              type: string
            idNutriologo:
              type: integer
            idZona:
              type: integer
              minimum: 1
            estatus:
              type: string
              example: Candidato
    responses:
      201:
        description: Candidato creado (idCandidato)
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(message='Se requiere un objeto JSON'), 400
    nombre, telefono = data.get('nombre'), data.get('telefono')
    id_nutriologo = data.get('idNutriologo')
    id_zona = data.get('idZona')
    estatus = data.get('estatus')
    if not isinstance(nombre, str) or not nombre.strip() or len(nombre) > 250:
        return jsonify(message='nombre es requerido, máximo 250 caracteres'), 400
    if telefono is not None and (not isinstance(telefono, str) or len(telefono) > 250):
        return jsonify(message='telefono debe ser texto, máximo 250 caracteres'), 400
    if type(id_nutriologo) is not int or not 1 <= id_nutriologo <= 2147483647:
        return jsonify(message='idNutriologo debe ser un entero positivo'), 400
    if type(id_zona) is not int or not 1 <= id_zona <= 2147483647:
        return jsonify(message='idZona debe ser un entero positivo'), 400
    if not isinstance(estatus, str) or not estatus.strip():
        return jsonify(message="estatus debe ser texto y no puede estar vacio")

    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('''INSERT INTO dbo.Candidato (nombre, telefono, idNutriologo, idZona, estatus)
                              OUTPUT INSERTED.idCandidato VALUES (%s,%s,%s,%s,%s)''',
                           (nombre.strip(), telefono, id_nutriologo,id_zona, estatus.strip()))
            candidato = cursor.fetchone()
        cnx.commit()
        return jsonify(candidato), 201
    except Exception:
        if cnx is not None:
            cnx.rollback()
        current_app.logger.exception('Error al crear candidato')
        return jsonify(message='Error al crear candidato'), 500
    finally:
        if cnx is not None:
            cnx.close()


@app.route('/survey_send', methods=['POST'])
@token_required
def send_survey(current_user):
    """Guardar resultado del cuestionario
    ---
    parameters:
      - name: survey_data
        in: body
        required: true
        schema:
          type: object
          required: [puntajeFinal, fechaResumen, idCandidato, idCuestionario]
          properties:
            puntajeFinal:
              type: integer
            fechaResumen:
              type: integer
              format: int64
              description: Timestamp Unix en segundos
            idCandidato:
              type: integer
            idCuestionario:
              type: integer
    responses:
      201:
        description: Resultado guardado (idResumen)
    """
    data = request.get_json(silent=True)
    campos = ('puntajeFinal', 'fechaResumen', 'idCandidato', 'idCuestionario')
    if not isinstance(data, dict) or any(type(data.get(c)) is not int for c in campos):
        return jsonify(message='Se requieren puntajeFinal, fechaResumen, idCandidato e idCuestionario enteros'), 400
    if not -2147483648 <= data['puntajeFinal'] <= 2147483647 or any(
            not 1 <= data[c] <= 2147483647 for c in ('idCandidato', 'idCuestionario')):
        return jsonify(message='Puntaje o identificadores fuera de rango'), 400
    if not 0 <= data['fechaResumen'] <= 253402300799:
        return jsonify(message='fechaResumen debe ser un timestamp Unix en segundos, no milisegundos'), 400
    try:
        fecha = datetime.datetime.fromtimestamp(data['fechaResumen'], datetime.timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError, OSError):
        return jsonify(message='fechaResumen debe ser un timestamp Unix válido en segundos'), 400
    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('SELECT idCandidato FROM dbo.Candidato WHERE idCandidato=%s', (data['idCandidato'],))
            candidato = cursor.fetchone()
            if candidato is None:
                return jsonify(message='Candidato no encontrado'), 404
            cursor.execute('SELECT idCuestionario FROM dbo.Cuestionario WHERE idCuestionario=%s', (data['idCuestionario'],))
            if cursor.fetchone() is None:
                return jsonify(message='Cuestionario no encontrado'), 404
            cursor.execute('''INSERT INTO dbo.Resumen (puntajeFinal, fechaResumen, idCandidato, idCuestionario)
                              OUTPUT INSERTED.idResumen VALUES (%s,%s,%s,%s)''',
                           (data['puntajeFinal'], fecha, data['idCandidato'], data['idCuestionario']))
            resumen = cursor.fetchone()
        cnx.commit()
        return jsonify(resumen), 201
    except Exception:
        if cnx is not None:
            cnx.rollback()
        current_app.logger.exception('Error al guardar resultado')
        return jsonify(message='Error al guardar resultado'), 500
    finally:
        if cnx is not None:
            cnx.close()


#Endpoint 4

@app.route('/nutriologos/<int:id_nutriologo>/zonas/<int:id_zona>/personas', methods=['GET'])
@token_required
def get_cantidad_personas(current_user, id_nutriologo, id_zona):
    """Cantidad de candidatos del nutriólogo en una zona asignada
    ---
    tags:
      - Nutriologos
    parameters:
      - {name: id_nutriologo, in: path, type: integer, required: true}
      - {name: id_zona, in: path, type: integer, required: true}
    responses:
      200:
        description: Número de personas, incluyendo cero para una zona sin candidatos
        schema: {type: integer}
      404:
        description: Zona no asignada al nutriólogo
    """
    if not all(1 <= valor <= 2147483647 for valor in (id_nutriologo, id_zona)):
        return jsonify(message='Los identificadores deben ser enteros positivos válidos'), 400

    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('''SELECT COUNT_BIG(c.idCandidato) AS cantidad
                              FROM dbo.ZonaAsignadaNutriologo a
                              LEFT JOIN dbo.Candidato c ON c.idZona = a.idZona
                                  AND c.idNutriologo = a.idNutriologo
                              WHERE a.idNutriologo = %s AND a.idZona = %s
                              GROUP BY a.idNutriologo, a.idZona''', (id_nutriologo, id_zona))
            fila = cursor.fetchone()
        if fila is None:
            return jsonify(message='Zona no asignada al nutriólogo'), 404
        return jsonify(fila['cantidad'])
    except Exception:
        current_app.logger.exception('Error al contar personas de la zona')
        return jsonify(message='Error al contar personas de la zona'), 500
    finally:
        if cnx is not None:
            cnx.close()


PREGUNTA_ESCOLARIDAD = 2
PREGUNTA_SALUD = 10


@app.route('/nutriologos/<int:id_nutriologo>/zonas/<int:id_zona>/escolaridad', methods=['GET'])
@token_required
def get_escolaridad(current_user, id_nutriologo, id_zona):
    if not all(1 <= valor <= 2147483647 for valor in (id_nutriologo, id_zona)):
        return jsonify(message='Los identificadores deben ser enteros positivos válidos'), 400
    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('''SELECT 1 AS asignada FROM dbo.ZonaAsignadaNutriologo
                              WHERE idNutriologo = %s AND idZona = %s''', (id_nutriologo, id_zona))
            if cursor.fetchone() is None:
                return jsonify(message='Zona no asignada al nutriólogo'), 404
            cursor.execute('''
                WITH Ultimos AS (
                    SELECT s.idResumen, s.puntajeFinal,
                           ROW_NUMBER() OVER (PARTITION BY c.idCandidato
                               ORDER BY s.fechaResumen DESC, s.idResumen DESC) AS orden
                    FROM dbo.Candidato c
                    JOIN dbo.Resumen s ON s.idCandidato = c.idCandidato
                    JOIN dbo.Pregunta p ON p.idCuestionario = s.idCuestionario
                    WHERE c.idNutriologo = %s AND c.idZona = %s AND p.idPregunta = %s
                )
                SELECT r.idRespuesta, r.textoRespuesta AS etiqueta, COUNT_BIG(u.idResumen) AS cantidad
                FROM dbo.Respuesta r
                LEFT JOIN dbo.RespuestasCandidato rc ON rc.idRespuesta = r.idRespuesta
                LEFT JOIN Ultimos u ON u.idResumen = rc.idResumen AND u.orden = 1
                WHERE r.idPregunta = %s
                GROUP BY r.idRespuesta, r.textoRespuesta
                ORDER BY r.idRespuesta
            ''', (id_nutriologo, id_zona, PREGUNTA_ESCOLARIDAD, PREGUNTA_ESCOLARIDAD))
            return jsonify([{'nivel': fila['etiqueta'], 'cantidad': fila['cantidad']}
                            for fila in cursor.fetchall()])
    except Exception:
        current_app.logger.exception('Error al consultar el indicador nivel')
        return jsonify(message='Error al consultar el indicador'), 500
    finally:
        if cnx is not None:
            cnx.close()


@app.route('/nutriologos/<int:id_nutriologo>/zonas/<int:id_zona>/salud', methods=['GET'])
@token_required
def get_salud(current_user, id_nutriologo, id_zona):
    if not all(1 <= valor <= 2147483647 for valor in (id_nutriologo, id_zona)):
        return jsonify(message='Los identificadores deben ser enteros positivos válidos'), 400
    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('''SELECT 1 AS asignada FROM dbo.ZonaAsignadaNutriologo
                              WHERE idNutriologo = %s AND idZona = %s''', (id_nutriologo, id_zona))
            if cursor.fetchone() is None:
                return jsonify(message='Zona no asignada al nutriólogo'), 404
            cursor.execute('''
                WITH Ultimos AS (
                    SELECT s.idResumen, s.puntajeFinal,
                           ROW_NUMBER() OVER (PARTITION BY c.idCandidato
                               ORDER BY s.fechaResumen DESC, s.idResumen DESC) AS orden
                    FROM dbo.Candidato c
                    JOIN dbo.Resumen s ON s.idCandidato = c.idCandidato
                    JOIN dbo.Pregunta p ON p.idCuestionario = s.idCuestionario
                    WHERE c.idNutriologo = %s AND c.idZona = %s AND p.idPregunta = %s
                )
                SELECT r.idRespuesta, r.textoRespuesta AS etiqueta, COUNT_BIG(u.idResumen) AS cantidad
                FROM dbo.Respuesta r
                LEFT JOIN dbo.RespuestasCandidato rc ON rc.idRespuesta = r.idRespuesta
                LEFT JOIN Ultimos u ON u.idResumen = rc.idResumen AND u.orden = 1
                WHERE r.idPregunta = %s
                GROUP BY r.idRespuesta, r.textoRespuesta
                ORDER BY r.idRespuesta
            ''', (id_nutriologo, id_zona, PREGUNTA_SALUD, PREGUNTA_SALUD))
            return jsonify([{'acceso': fila['etiqueta'], 'cantidad': fila['cantidad']}
                            for fila in cursor.fetchall()])
    except Exception:
        current_app.logger.exception('Error al consultar el indicador acceso')
        return jsonify(message='Error al consultar el indicador'), 500
    finally:
        if cnx is not None:
            cnx.close()


@app.route('/nutriologos/<int:id_nutriologo>/zonas/<int:id_zona>/nivel-socioeconomico', methods=['GET'])
@token_required
def get_nivel_socioeconomico(current_user, id_nutriologo, id_zona):
    if not all(1 <= valor <= 2147483647 for valor in (id_nutriologo, id_zona)):
        return jsonify(message='Los identificadores deben ser enteros positivos válidos'), 400
    cnx = None
    try:
        cnx = MSSql.mssql_connect(mssql_params)
        with cnx.cursor(as_dict=True) as cursor:
            if MSSql.obtener_nutriologo(cursor, current_user) is None:
                return jsonify(message='Usuario inexistente o inactivo'), 403
            cursor.execute('''SELECT 1 AS asignada FROM dbo.ZonaAsignadaNutriologo
                              WHERE idNutriologo = %s AND idZona = %s''', (id_nutriologo, id_zona))
            if cursor.fetchone() is None:
                return jsonify(message='Zona no asignada al nutriólogo'), 404
            cursor.execute('''
                WITH Ultimos AS (
                    SELECT s.idResumen, s.puntajeFinal,
                           ROW_NUMBER() OVER (PARTITION BY c.idCandidato
                               ORDER BY s.fechaResumen DESC, s.idResumen DESC) AS orden
                    FROM dbo.Candidato c
                    JOIN dbo.Resumen s ON s.idCandidato = c.idCandidato
                    JOIN dbo.Pregunta p ON p.idCuestionario = s.idCuestionario
                    WHERE c.idNutriologo = %s AND c.idZona = %s AND p.idPregunta = %s
                )
                SELECT rango.etiqueta, COUNT_BIG(u.idResumen) AS cantidad
                FROM (VALUES
                    (0, 19, N'Muy alto riesgo / Pobreza extrema'),
                    (20, 39, N'Alto riesgo / Pobreza moderada'),
                    (40, 59, N'Vulnerable por carencias sociales'),
                    (60, 79, N'Medio / Estrato medio-bajo'),
                    (80, 100, N'No pobre / Estrato medio-alto')
                ) AS rango(minimo, maximo, etiqueta)
                LEFT JOIN Ultimos u ON u.orden = 1 AND u.puntajeFinal BETWEEN rango.minimo AND rango.maximo
                GROUP BY rango.minimo, rango.etiqueta
                ORDER BY rango.minimo
            ''', (id_nutriologo, id_zona, PREGUNTA_ESCOLARIDAD))
            return jsonify([{'vulnerabilidad': fila['etiqueta'], 'cantidad': fila['cantidad']}
                            for fila in cursor.fetchall()])
    except Exception:
        current_app.logger.exception('Error al consultar el indicador vulnerabilidad')
        return jsonify(message='Error al consultar el indicador'), 500
    finally:
        if cnx is not None:
            cnx.close()




Swagger(app, template={"info": {"title": "API unificada", "version": "1.0.0"}})

# Se conecta al iniciar, tanto con Gunicorn como con python3 directamente.
if not TOKENS_SECRET_KEY or not mssql_params['DB_PASSWORD']:
    raise SystemExit('Configura NUTRIOLOGO_JWT_SECRET y DB_PASSWORD.')
MSSql.mssql_params = mssql_params
MSSql.cnx = MSSql.mssql_connect(mssql_params)

if __name__ == '__main__':
    # Para HTTPS, usar el servicio Gunicorn incluido.
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', '10201')), debug=False, threaded=False)

