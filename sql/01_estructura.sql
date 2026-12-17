-- =====================================================================
-- Intranet: estructura de la base de datos
-- =====================================================================
-- Crea las tablas que necesita la aplicación. Se puede ejecutar varias
-- veces sin problema: no borra nada ni toca las tablas que ya existan.
--
-- Uso (desde la raíz del proyecto):
--
--   1) Crear la base de datos (solo la primera vez):
--        createdb -U postgres -E UTF8 intranet_db
--
--   2) Crear la estructura:
--        psql -U postgres -d intranet_db -v ON_ERROR_STOP=1 -f sql/01_estructura.sql
--
-- El nombre de la base de datos debe coincidir con DB_NAME del fichero .env
-- Debe mantenerse en sintonía con app/models.py
-- =====================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- ---------------------------------------------------------------------
-- Listín telefónico
-- ---------------------------------------------------------------------
-- Se rellena con app/importar_listin_v2.py a partir de un Excel.
-- Ese script reinicia la secuencia "listin_telefonico_id_seq", por eso
-- el id es SERIAL (que crea la secuencia con ese nombre).
CREATE TABLE IF NOT EXISTS listin_telefonico (
    id              SERIAL       PRIMARY KEY,
    nombre          VARCHAR(100) NOT NULL,
    apellidos       VARCHAR(150) NOT NULL,
    tipo_personal   VARCHAR(50)  NOT NULL,
    sede            VARCHAR(100),
    despacho        VARCHAR(50),
    departamento    VARCHAR(150),
    cargo           VARCHAR(150),
    extension       VARCHAR(50),
    telefono        VARCHAR(30),
    fecha_creacion  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE  listin_telefonico                IS 'Listín telefónico de la organización';
COMMENT ON COLUMN listin_telefonico.tipo_personal  IS 'Tipo de personal (PDI / PAS)';
COMMENT ON COLUMN listin_telefonico.sede           IS 'Sede en la que trabaja la persona';
COMMENT ON COLUMN listin_telefonico.extension      IS 'Extensión interna (NULL si no tiene)';
COMMENT ON COLUMN listin_telefonico.telefono       IS 'Teléfono directo (NULL si no tiene)';
COMMENT ON COLUMN listin_telefonico.fecha_creacion IS 'Fecha en la que se dio de alta el registro';

COMMIT;
