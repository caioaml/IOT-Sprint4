# 🔗 Integração com Azure SQL Server

## 📋 Requisitos Cumpridos

### ✅ Banco de Dados em Nuvem (Obrigatório)
- **Azure SQL Server** (PaaS da Microsoft)
- Server: `sql-server-cp3-rm555997-eastus2.database.windows.net`
- Database: `financeiro_db`
- Região: East US 2

### ✅ CRUD Completo
Implementado em `database.py`:

**CREATE:**
- `insert_detection()` - Insere nova detecção
- `create_relatorio()` - Cria relatório

**READ:**
- `get_all_detections()` - Lista todas detecções
- `get_latest_by_vaga()` - Última detecção por vaga
- `get_all_usuarios()` - Lista usuários
- `get_all_setores()` - Lista setores
- `get_all_relatorios()` - Lista relatórios

**UPDATE:**
- Lógica via último registro (temporal)

**DELETE:**
- `delete_all_detections()` - Remove detecções

### ✅ Registros Reais Inseridos
Mínimo 2 registros via:
- Detecção automática do sistema
- Migração do SQLite existente

### ✅ Tabelas Relacionadas
```
usuarios (1) ──── (N) detections (N) ──── (1) setores
                       │
                       │ (1)
                       │
                       ▼
                  relatorios (N)
```

## 📊 Schema do Banco

### Tabela: `detections`
```sql
CREATE TABLE detections (
    id INT IDENTITY(1,1) PRIMARY KEY,
    vaga_id NVARCHAR(10) NOT NULL,
    xmin FLOAT, ymin FLOAT, xmax FLOAT, ymax FLOAT,
    confidence FLOAT,
    class NVARCHAR(50),
    placa NVARCHAR(20),
    usuario_id INT FOREIGN KEY REFERENCES usuarios(id),
    setor_id INT FOREIGN KEY REFERENCES setores(id),
    ts_send FLOAT,
    ts_received DATETIME DEFAULT GETDATE()
);
```

### Tabela: `usuarios`
```sql
CREATE TABLE usuarios (
    id INT IDENTITY(1,1) PRIMARY KEY,
    nome NVARCHAR(100) NOT NULL,
    email NVARCHAR(100) NOT NULL UNIQUE,
    senha_hash NVARCHAR(255),
    setor_id INT FOREIGN KEY REFERENCES setores(id),
    role NVARCHAR(20) DEFAULT 'operador',
    ativo BIT DEFAULT 1,
    created_at DATETIME DEFAULT GETDATE()
);
```

### Tabela: `setores`
```sql
CREATE TABLE setores (
    id INT IDENTITY(1,1) PRIMARY KEY,
    nome NVARCHAR(50) NOT NULL UNIQUE,
    capacidade INT NOT NULL DEFAULT 4,
    localizacao NVARCHAR(100),
    ativo BIT DEFAULT 1,
    created_at DATETIME DEFAULT GETDATE()
);
```

### Tabela: `relatorios`
```sql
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
    created_at DATETIME DEFAULT GETDATE()
);
```

## 🔧 Configuração

### 1. Liberar Firewall
```bash
# Linux/Mac
chmod +x setup_firewall.sh
./setup_firewall.sh

# Windows
setup_firewall.bat
```

### 2. Executar Schema
No Azure Portal:
1. SQL databases → financeiro_db
2. Query editor
3. Login: user-cp3 / Fiap@2tdsvms
4. Executar `schema_azure.sql`

### 3. Testar Conexão
```bash
python test_azure_connection.py
```

### 4. Migrar Dados (se tiver SQLite)
```bash
python migrate_to_azure.py
```

### 5. Iniciar Sistema
```bash
python run.py
```

## 📡 Novos Endpoints

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/usuarios` | GET | Lista usuários |
| `/setores` | GET | Lista setores |
| `/relatorios` | GET | Lista relatórios |
| `/relatorio/gerar` | POST | Gera relatório |
| `/analytics/ocupacao-hora` | GET | Ocupação por hora |
| `/analytics/placas-frequentes` | GET | Placas frequentes |
| `/health` | GET | Status do sistema |

## 🔍 Queries Complexas

### Query 1: Ocupação por Hora
```sql
SELECT 
    DATEPART(HOUR, ts_received) as hora,
    COUNT(DISTINCT vaga_id) as vagas_ocupadas,
    COUNT(*) as total_deteccoes
FROM detections
WHERE CAST(ts_received AS DATE) = CAST(GETDATE() AS DATE)
GROUP BY DATEPART(HOUR, ts_received)
```

### Query 2: Placas Mais Frequentes
```sql
SELECT TOP 10
    placa,
    COUNT(*) as frequencia,
    MIN(ts_received) as primeira_deteccao,
    MAX(ts_received) as ultima_deteccao
FROM detections
WHERE placa IS NOT NULL
GROUP BY placa
ORDER BY frequencia DESC
```

### Query 3: Taxa de Ocupação por Setor
```sql
SELECT 
    s.nome as setor,
    COUNT(DISTINCT d.vaga_id) as vagas_ocupadas,
    s.capacidade,
    ROUND((CAST(COUNT(DISTINCT d.vaga_id) AS FLOAT) / s.capacidade * 100), 2) as taxa_ocupacao
FROM setores s
LEFT JOIN detections d ON d.setor_id = s.id
GROUP BY s.nome, s.capacidade
```

## 📈 Views Criadas

### vw_status_vagas
Status atual de todas as vagas com informações de setor e usuário.

### vw_stats_setor
Estatísticas agregadas por setor (ocupação, detecções, placas).

## 🔐 Stored Procedures

### sp_gerar_relatorio_diario
Gera relatório automático com métricas do dia.
```sql
EXEC sp_gerar_relatorio_diario @setor_id = 1, @usuario_id = 1
```

## 🧪 Testes

### Teste 1: Inserir Detecção
```bash
curl -X POST http://localhost:5000/detect \
  -H "Content-Type: application/json" \
  -d '{
    "vaga_id": "V1",
    "bbox": [78, 286, 364, 493],
    "confidence": 0.95,
    "class": "motorcycle",
    "placa": "TEST123",
    "ts": 1234567890,
    "usuario_id": 1,
    "setor_id": 1
  }'
```

### Teste 2: Consultar Vagas
```bash
curl http://localhost:5000/vagas
```

### Teste 3: Gerar Relatório
```bash
curl -X POST http://localhost:5000/relatorio/gerar \
  -H "Content-Type: application/json" \
  -d '{"setor_id": 1, "usuario_id": 1}'
```

## 🎓 Evidências para Entrega

### Banco de Dados
- ✅ Azure SQL Server (nuvem)
- ✅ 4 tabelas relacionadas
- ✅ CRUD completo implementado
- ✅ 2+ registros reais inseridos

### Código
- ✅ `config.py` - Configurações
- ✅ `database.py` - Funções BD
- ✅ `app.py` - API REST
- ✅ `schema_azure.sql` - Schema completo

### Documentação
- ✅ README com instruções
- ✅ Modelo ER documentado
- ✅ Queries complexas
- ✅ Scripts de teste

## 🚀 Demonstração

1. Executar `python run.py`
2. Abrir dashboard: http://localhost:5000
3. Rodar detecção: `python scripts/detect_vagas_fixas.py --source video.mp4 --simulate-plates`
4. Mostrar dados no dashboard atualizando
5. Consultar endpoints via Postman/curl

## 📞 Troubleshooting

**Erro: "Login failed for user"**
- Verificar credenciais em `config.py`
- Liberar firewall: `setup_firewall.bat`

**Erro: "Table does not exist"**
- Executar `schema_azure.sql` no Azure Portal

**Erro: "Unable to connect"**
- Verificar internet
- Testar: `python test_azure_connection.py`

---

**Status**: ✅ Integração completa com Azure SQL Server