-- La seed ya contiene EFECTIVO, TRANSFERENCIA, DEBITO, CREDITO y OTRO.
-- Solo asegura que existan los cuatro permitidos, sin duplicar nombres ni
-- modificar registros (ni IDs) usados por datos operativos existentes.
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS medios_pago (
    medio_pago_id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,
    activo INTEGER NOT NULL DEFAULT 1
);
INSERT INTO medios_pago (nombre, activo)
SELECT 'EFECTIVO', 1
WHERE NOT EXISTS (
    SELECT 1 FROM medios_pago WHERE nombre COLLATE NOCASE = 'EFECTIVO'
);
INSERT INTO medios_pago (nombre, activo)
SELECT 'TRANSFERENCIA', 1
WHERE NOT EXISTS (
    SELECT 1 FROM medios_pago WHERE nombre COLLATE NOCASE = 'TRANSFERENCIA'
);
INSERT INTO medios_pago (nombre, activo)
SELECT 'DEBITO', 1
WHERE NOT EXISTS (
    SELECT 1 FROM medios_pago
    WHERE nombre COLLATE NOCASE IN ('DEBITO', 'Débito')
);
INSERT INTO medios_pago (nombre, activo)
SELECT 'CREDITO', 1
WHERE NOT EXISTS (
    SELECT 1 FROM medios_pago
    WHERE nombre COLLATE NOCASE IN ('CREDITO', 'Crédito')
);
COMMIT;
