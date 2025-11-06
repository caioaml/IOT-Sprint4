-- =====================================================
-- MOTOMAP AI - SCHEMA AZURE SQL SERVER
-- =====================================================

-- Usar banco de dados
USE financeiro_db;
GO

-- =====================================================
-- TABELA: setores
-- =====================================================
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='setores' AND xtype='U')
CREATE TABLE setores (
    id INT IDENTITY(1,1) PRIMARY KEY,
    nome NVARCHAR(50) NOT NULL UNIQUE,
    capacidade INT NOT NULL DEFAULT 4,
    localizacao NVARCHAR(100),
    ativo BIT DEFAULT 1,
    created_at DATETIME DEFAULT GETDATE()
);
GO

-- Inserir setores iniciais
IF NOT EXISTS (SELECT * FROM setores)
BEGIN
    INSERT INTO setores (nome, capacidade, localizacao) VALUES
    ('Setor 1', 4, 'Entrada Principal'),
    ('Setor 2', 6, 'Lateral Esquerda'),
    ('Setor 3', 8, 'Fundos');
END
GO

-- =====================================================
-- TABELA: usuarios
-- =====================================================
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='usuarios' AND xtype='U')
CREATE TABLE usuarios (
    id INT IDENTITY(1,1) PRIMARY KEY,
    nome NVARCHAR(100) NOT NULL,
    email NVARCHAR(100) NOT NULL UNIQUE,
    senha_hash NVARCHAR(255),
    setor_id INT FOREIGN KEY REFERENCES setores(id),
    role NVARCHAR(20) DEFAULT 'operador',
    ativo BIT DEFAULT 1,
    created_at DATETIME DEFAULT GETDATE(),
    
    CONSTRAINT chk_role CHECK (role IN ('admin', 'operador', 'visualizador'))
);
GO

-- Inserir usuários de exemplo
IF NOT EXISTS (SELECT * FROM usuarios)
BEGIN
    INSERT INTO usuarios (nome, email, senha_hash, setor_id, role) VALUES
    ('João Silva', 'joao@motomap.com', 'hash123', 1, 'admin'),
    ('Maria Santos', 'maria@motomap.com', 'hash456', 1, 'operador'),
    ('Pedro Costa', 'pedro@motomap.com', 'hash789', 2, 'visualizador');
END
GO

-- =====================================================
-- TABELA: detections
-- =====================================================
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='detections' AND xtype='U')
CREATE TABLE detections (
    id INT IDENTITY(1,1) PRIMARY KEY,
    vaga_id NVARCHAR(10) NOT NULL,
    xmin FLOAT,
    ymin FLOAT,
    xmax FLOAT,
    ymax FLOAT,
    confidence FLOAT,
    class NVARCHAR(50),
    placa NVARCHAR(20),
    usuario_id INT FOREIGN KEY REFERENCES usuarios(id),
    setor_id INT FOREIGN KEY REFERENCES setores(id) DEFAULT 1,
    ts_send FLOAT,
    ts_received DATETIME DEFAULT GETDATE()
);
GO

-- Índices para performance
CREATE INDEX idx_vaga_id ON detections(vaga_id);
CREATE INDEX idx_ts_received ON detections(ts_received);
CREATE INDEX idx_placa ON detections(placa);
CREATE INDEX idx_setor_id ON detections(setor_id);
GO

-- =====================================================
-- TABELA: relatorios
-- =====================================================
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='relatorios' AND xtype='U')
CREATE TABLE relatorios (
    id INT IDENTITY(1,1) PRIMARY KEY,
    tipo NVARCHAR(50) NOT NULL,
    periodo_inicio DATETIME,
    periodo_fim DATETIME,
    setor_id INT FOREIGN KEY REFERENCES setores(id),
    total_deteccoes INT,
    vagas_ocupadas INT,
    taxa_ocupacao DECIMAL(5,2),
    placas_identificadas INT,
    dados_json NVARCHAR(MAX),
    gerado_por INT FOREIGN KEY REFERENCES usuarios(id),
    created_at DATETIME DEFAULT GETDATE(),
    
    CONSTRAINT chk_tipo CHECK (tipo IN ('diario', 'semanal', 'mensal', 'customizado'))
);
GO

-- =====================================================
-- VIEWS
-- =====================================================

-- View: Status atual das vagas
IF EXISTS (SELECT * FROM sys.views WHERE name = 'vw_status_vagas')
    DROP VIEW vw_status_vagas;
GO

CREATE VIEW vw_status_vagas AS
SELECT 
    s.nome as setor,
    d.vaga_id,
    d.placa,
    d.confidence,
    d.ts_received,
    u.nome as registrado_por
FROM detections d
INNER JOIN setores s ON d.setor_id = s.id
LEFT JOIN usuarios u ON d.usuario_id = u.id
WHERE d.id IN (
    SELECT MAX(id) 
    FROM detections 
    GROUP BY vaga_id
);
GO

-- View: Estatísticas por setor
IF EXISTS (SELECT * FROM sys.views WHERE name = 'vw_stats_setor')
    DROP VIEW vw_stats_setor;
GO

CREATE VIEW vw_stats_setor AS
SELECT 
    s.nome as setor,
    COUNT(DISTINCT d.vaga_id) as vagas_ocupadas,
    s.capacidade,
    ROUND((CAST(COUNT(DISTINCT d.vaga_id) AS FLOAT) / s.capacidade * 100), 2) as taxa_ocupacao,
    COUNT(d.id) as total_deteccoes,
    SUM(CASE WHEN d.placa IS NOT NULL THEN 1 ELSE 0 END) as placas_identificadas
FROM setores s
LEFT JOIN detections d ON d.setor_id = s.id
WHERE CAST(d.ts_received AS DATE) >= CAST(GETDATE() AS DATE)
GROUP BY s.id, s.nome, s.capacidade;
GO

-- =====================================================
-- STORED PROCEDURE: Gerar Relatório
-- =====================================================
IF EXISTS (SELECT * FROM sys.procedures WHERE name = 'sp_gerar_relatorio_diario')
    DROP PROCEDURE sp_gerar_relatorio_diario;
GO

CREATE PROCEDURE sp_gerar_relatorio_diario
    @setor_id INT,
    @usuario_id INT
AS
BEGIN
    DECLARE @relatorio_id INT;
    DECLARE @total_deteccoes INT;
    DECLARE @vagas_ocupadas INT;
    DECLARE @taxa_ocupacao DECIMAL(5,2);
    DECLARE @placas_identificadas INT;
    
    -- Calcular métricas
    SELECT 
        @total_deteccoes = COUNT(*),
        @vagas_ocupadas = COUNT(DISTINCT vaga_id),
        @placas_identificadas = SUM(CASE WHEN placa IS NOT NULL THEN 1 ELSE 0 END)
    FROM detections
    WHERE setor_id = @setor_id
    AND CAST(ts_received AS DATE) = CAST(GETDATE() AS DATE);
    
    -- Calcular taxa de ocupação
    SELECT @taxa_ocupacao = (CAST(@vagas_ocupadas AS FLOAT) / capacidade * 100)
    FROM setores WHERE id = @setor_id;
    
    -- Inserir relatório
    INSERT INTO relatorios (
        tipo, periodo_inicio, periodo_fim, setor_id,
        total_deteccoes, vagas_ocupadas, taxa_ocupacao,
        placas_identificadas, gerado_por
    ) VALUES (
        'diario', 
        CAST(GETDATE() AS DATE), 
        DATEADD(day, 1, CAST(GETDATE() AS DATE)), 
        @setor_id,
        @total_deteccoes, 
        @vagas_ocupadas, 
        @taxa_ocupacao,
        @placas_identificadas, 
        @usuario_id
    );
    
    SET @relatorio_id = SCOPE_IDENTITY();
    
    SELECT @relatorio_id as relatorio_id;
END
GO