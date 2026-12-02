cnx = None
mssql_params = {}

# Tablas y columnas utilizadas por la API. Los identificadores no se pueden
# pasar como parámetros SQL, por eso se comprueban antes de formar la consulta.
COLUMNAS_PERMITIDAS = {
    'ConfiguracionPregunta': {'styleOverrides', 'imageOverrides', 'idVariante', 'idCuestionario', 'idNutriologo', 'idConfiguracion'},
    'Pregunta': {'idCuestionario'},
    'Respuesta': {'idPregunta'},
    'Nutriologo': {'idRol', 'activo'},
    'NotaAdministrativa': {'idCandidato', 'idNutriologo', 'textoNota', 'idNota'},
    'Candidato': {'nombre', 'telefono', 'idZona', 'idNutriologo', 'idCandidato'},
    'TemplateVariante': set(),
    'Zona': set(),
    'users': {'username', 'password'},
}

def validar_columnas(table_name, *columnas):
    if table_name not in COLUMNAS_PERMITIDAS or any(c not in COLUMNAS_PERMITIDAS[table_name] for c in columnas):
        raise ValueError('Tabla o columna no permitida')


def mssql_connect(sql_creds):
    import pymssql
    cnx = pymssql.connect(
        server=sql_creds['DB_HOST'],
        user=sql_creds['DB_USER'],
        password=sql_creds['DB_PASSWORD'],
        database=sql_creds['DB_NAME'])
    return cnx

def read_user_data(table_name, username):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name, 'username')
    read = "SELECT * FROM {} WHERE username = %s".format(table_name)
    #print(read)
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read, (username,))
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read, (username,))
        a = cursor.fetchall()
        cursor.close()
        return a
    except Exception as e:
        raise TypeError("read_user_data: %s" % e)

def sql_read_all(table_name):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name)
    read = 'SELECT * FROM %s' % table_name
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read)
        a = cursor.fetchall()
        cursor.close()
        return a
    except Exception as e:
        raise TypeError("sql_read_where:%s" % e)

def sql_read_where(table_name, d_where):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name, *d_where)
    if not d_where:
        raise ValueError('Se requiere al menos una condición')
    condiciones = [f"{k} IS NULL" if v is None else f"{k} = %s" for k, v in d_where.items()]
    params = tuple(int(v) if isinstance(v, bool) else v for v in d_where.values() if v is not None)
    read = 'SELECT * FROM %s WHERE ' % table_name + ' AND '.join(condiciones)
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read, params)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(read, params)
        a = cursor.fetchall()
        cursor.close()
        return a
    except Exception as e:
        raise TypeError("sql_read_where:%s" % e)

def sql_insert_row_into(table_name, d):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name, *d)
    if not d:
        raise ValueError('Se requiere al menos una columna')
    keys = ""
    values = ""
    data = []
    for k in d:
        keys += k + ','
        values += "%s,"
        if isinstance(d[k],bool):
            data.append(int(d[k] == True))
        else:
            data.append(d[k])
    keys = keys[:-1]
    values = values[:-1]
    insert = 'INSERT INTO %s (%s) VALUES (%s)'  % (table_name, keys, values)
    data = tuple(data)
    #print(insert)
    #print(data)
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(insert, data)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(insert, data)
        cnx.commit()
        id_new = cursor.lastrowid
        cursor.close()
        return id_new
    except Exception as e:
        raise TypeError("sql_insert_row_into:%s" % e)

def sql_update_where(table_name, d_field, d_where):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name, *d_field, *d_where)
    if not d_field or not d_where:
        raise ValueError('Se requieren campos y condiciones')
    campos = [f"{k} = %s" for k in d_field]
    condiciones = [f"{k} IS NULL" if v is None else f"{k} = %s" for k, v in d_where.items()]
    params = tuple(int(v) if isinstance(v, bool) else v for v in d_field.values()) + tuple(
        int(v) if isinstance(v, bool) else v for v in d_where.values() if v is not None)
    update = 'UPDATE %s SET ' % table_name + ', '.join(campos) + ' WHERE ' + ' AND '.join(condiciones)
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            a = cursor.execute(update, params)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            a = cursor.execute(update, params)
        cnx.commit()
        cursor.close()
        return a
    except Exception as e:
        raise TypeError("sql_update_where:%s" % e)

def sql_delete_where(table_name, d_where):
    import pymssql
    global cnx, mssql_params
    validar_columnas(table_name, *d_where)
    if not d_where:
        raise ValueError('Se requiere al menos una condición')
    condiciones = [f"{k} IS NULL" if v is None else f"{k} = %s" for k, v in d_where.items()]
    params = tuple(int(v) if isinstance(v, bool) else v for v in d_where.values() if v is not None)
    delete = 'DELETE FROM %s WHERE ' % table_name + ' AND '.join(condiciones)
    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            a = cursor.execute(delete, params)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            a = cursor.execute(delete, params)
        cnx.commit()
        cursor.close()
        return a
    except Exception as e:
        raise TypeError("sql_delete_where:%s" % e)
    
def sql_read_query(query, params=()):
    import pymssql
    global cnx, mssql_params

    try:
        try:
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(query, params)
        except pymssql._pymssql.InterfaceError:
            print("reconnecting...")
            cnx = mssql_connect(mssql_params)
            cursor = cnx.cursor(as_dict=True)
            cursor.execute(query, params)

        a = cursor.fetchall()
        cursor.close()
        return a

    except Exception as e:
        raise TypeError("sql_read_query: %s" % e)



def obtener_nutriologo(cursor, identity):
    # The shared helper file did not contain this function.
    if isinstance(identity, int) and not isinstance(identity, bool):
        cursor.execute("SELECT idNutriologo FROM dbo.Nutriologo WHERE idNutriologo = %s AND activo = 1", (identity,))
    else:
        cursor.execute("SELECT idNutriologo FROM dbo.Nutriologo WHERE correo = %s AND activo = 1", (identity,))
    return cursor.fetchone()
