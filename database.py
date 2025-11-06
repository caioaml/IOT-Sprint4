# database.py
"""
Funções para interação com Azure SQL Server
"""
import pyodbc
from datetime import datetime
from config import AZURE_CONNECTION_STRING

def get_db_connection():
    """Cria conexão com Azure SQL Server"""
    try:
        conn = pyodbc.connect(AZURE_CONNECTION_STRING)
        return conn
    except Exception as e:
        print(f"❌ Erro ao conectar ao banco: {e}")
        raise

def test_connection():
    """Testa conexão com banco"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT @@VERSION")
        version = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        print("✅ Conexão com Azure SQL bem-sucedida!")
        return True
    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        return False

def init_database():
    """Verifica se tabelas existem"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verifica tabelas
        cursor.execute("""
            SELECT COUNT(*) 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME IN ('setores', 'usuarios', 'detections', 'relatorios')
        """)
        count = cursor.fetchone()[0]
        
        if count < 4:
            print("⚠️  Tabelas não encontradas. Execute schema_azure.sql no Azure Portal!")
            return False
        
        print(f"✅ Banco inicializado! {count} tabelas encontradas.")
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro ao inicializar banco: {e}")
        return False

# =====================================================
# CRUD - DETECTIONS
# =====================================================

def insert_detection(vaga_id, bbox, conf, cls, placa, ts_send=None, usuario_id=None, setor_id=1):
    """INSERT - Insere nova detecção"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    xmin, ymin, xmax, ymax = bbox
    
    cursor.execute("""
        INSERT INTO detections 
        (vaga_id, xmin, ymin, xmax, ymax, confidence, class, placa, ts_send, usuario_id, setor_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (vaga_id, xmin, ymin, xmax, ymax, conf, cls, placa, ts_send, usuario_id, setor_id))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return True

def get_all_detections(limit=200):
    """SELECT - Lista todas detecções"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(f"""
        SELECT TOP {limit} 
            d.id, d.vaga_id, d.xmin, d.ymin, d.xmax, d.ymax,
            d.confidence, d.class, d.placa, d.ts_send, d.ts_received,
            s.nome as setor, u.nome as usuario
        FROM detections d
        LEFT JOIN setores s ON d.setor_id = s.id
        LEFT JOIN usuarios u ON d.usuario_id = u.id
        ORDER BY d.id DESC
    """)
    
    columns = [column[0] for column in cursor.description]
    result = []
    
    for row in cursor.fetchall():
        row_dict = dict(zip(columns, row))
        # Converter datetime para string
        if row_dict['ts_received']:
            row_dict['ts_received'] = row_dict['ts_received'].isoformat()
        result.append(row_dict)
    
    cursor.close()
    conn.close()
    return result

def get_latest_by_vaga():
    """SELECT - Última detecção de cada vaga"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT d.*, s.nome as setor_nome, u.nome as usuario_nome
        FROM detections d
        LEFT JOIN setores s ON d.setor_id = s.id
        LEFT JOIN usuarios u ON d.usuario_id = u.id
        WHERE d.id IN (
            SELECT MAX(id) FROM detections GROUP BY vaga_id
        )
        ORDER BY d.ts_received DESC
    """)
    
    columns = [column[0] for column in cursor.description]
    result = {}
    
    for row in cursor.fetchall():
        row_dict = dict(zip(columns, row))
        vaga_id = row_dict['vaga_id']
        
        result[vaga_id] = {
            "STATUS": "OCUPADA",
            "PLACA": row_dict['placa'] if row_dict['placa'] else "Não identificada",
            "CLASSE": row_dict['class'],
            "CONFIANCA": f"{(row_dict['confidence'] * 100):.1f}%" if row_dict['confidence'] else "0%",
            "TIMESTAMP": row_dict['ts_received'].isoformat() if row_dict['ts_received'] else None,
            "SETOR": row_dict['setor_nome'],
            "USUARIO": row_dict['usuario_nome'],
            "bbox": [row_dict['xmin'], row_dict['ymin'], row_dict['xmax'], row_dict['ymax']],
            "confidence": row_dict['confidence'],
            "class": row_dict['class'],
            "placa": row_dict['placa'] if row_dict['placa'] else "Não identificada",
            "ts": row_dict['ts_received'].isoformat() if row_dict['ts_received'] else None,
            "ocupada": True
        }
    
    cursor.close()
    conn.close()
    return result

def delete_all_detections():
    """DELETE - Limpa todas detecções"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM detections")
    rows_deleted = cursor.rowcount
    conn.commit()
    cursor.close()
    conn.close()
    return rows_deleted

# =====================================================
# ESTATÍSTICAS
# =====================================================

def get_statistics():
    """Estatísticas gerais do sistema"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Total detecções
    cursor.execute("SELECT COUNT(*) FROM detections")
    total = cursor.fetchone()[0]
    
    # Com placa
    cursor.execute("SELECT COUNT(*) FROM detections WHERE placa IS NOT NULL")
    com_placa = cursor.fetchone()[0]
    
    # Vagas ocupadas
    cursor.execute("SELECT COUNT(DISTINCT vaga_id) FROM detections")
    vagas_ocupadas = cursor.fetchone()[0]
    
    # Últimas placas
    cursor.execute("""
        SELECT TOP 10 placa, confidence, ts_received 
        FROM detections 
        WHERE placa IS NOT NULL 
        ORDER BY id DESC
    """)
    
    ultimas_placas = []
    for row in cursor.fetchall():
        ultimas_placas.append([
            row[0], 
            float(row[1]) if row[1] else 0, 
            row[2].isoformat() if row[2] else None
        ])
    
    cursor.close()
    conn.close()
    
    return {
        "total": total,
        "com_placa": com_placa,
        "vagas_ocupadas": vagas_ocupadas,
        "total_vagas": 4,
        "ultimas_placas": ultimas_placas
    }

# =====================================================
# CRUD - USUARIOS
# =====================================================

def get_all_usuarios():
    """SELECT - Lista usuários"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT u.id, u.nome, u.email, u.role, u.ativo, s.nome as setor
        FROM usuarios u
        LEFT JOIN setores s ON u.setor_id = s.id
        WHERE u.ativo = 1
        ORDER BY u.nome
    """)
    
    columns = [column[0] for column in cursor.description]
    result = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    return result

# =====================================================
# CRUD - SETORES
# =====================================================

def get_all_setores():
    """SELECT - Lista setores"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, nome, capacidade, localizacao, ativo
        FROM setores
        WHERE ativo = 1
        ORDER BY nome
    """)
    
    columns = [column[0] for column in cursor.description]
    result = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    return result

# =====================================================
# CRUD - RELATÓRIOS
# =====================================================

def create_relatorio(setor_id, usuario_id, tipo='diario'):
    """INSERT - Gera relatório"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("EXEC sp_gerar_relatorio_diario ?, ?", (setor_id, usuario_id))
    relatorio_id = cursor.fetchone()[0]
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return relatorio_id

def get_all_relatorios(limit=50):
    """SELECT - Lista relatórios"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(f"""
        SELECT TOP {limit}
            r.id, r.tipo, r.periodo_inicio, r.periodo_fim,
            r.total_deteccoes, r.vagas_ocupadas, r.taxa_ocupacao,
            r.placas_identificadas, r.created_at,
            s.nome as setor, u.nome as gerado_por
        FROM relatorios r
        LEFT JOIN setores s ON r.setor_id = s.id
        LEFT JOIN usuarios u ON r.gerado_por = u.id
        ORDER BY r.created_at DESC
    """)
    
    columns = [column[0] for column in cursor.description]
    result = []
    
    for row in cursor.fetchall():
        row_dict = dict(zip(columns, row))
        # Converter datetime
        for key in ['periodo_inicio', 'periodo_fim', 'created_at']:
            if row_dict[key]:
                row_dict[key] = row_dict[key].isoformat()
        result.append(row_dict)
    
    cursor.close()
    conn.close()
    return result

# =====================================================
# QUERIES COMPLEXAS (para demonstração)
# =====================================================

def query_ocupacao_por_hora():
    """Query complexa: Ocupação por hora do dia"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            DATEPART(HOUR, ts_received) as hora,
            COUNT(DISTINCT vaga_id) as vagas_ocupadas,
            COUNT(*) as total_deteccoes,
            COUNT(CASE WHEN placa IS NOT NULL THEN 1 END) as com_placa
        FROM detections
        WHERE CAST(ts_received AS DATE) = CAST(GETDATE() AS DATE)
        GROUP BY DATEPART(HOUR, ts_received)
        ORDER BY hora
    """)
    
    columns = [column[0] for column in cursor.description]
    result = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    cursor.close()
    conn.close()
    return result

def query_placas_mais_frequentes():
    """Query complexa: Placas mais frequentes"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT TOP 10
            placa,
            COUNT(*) as frequencia,
            MIN(ts_received) as primeira_deteccao,
            MAX(ts_received) as ultima_deteccao,
            AVG(confidence) as confianca_media
        FROM detections
        WHERE placa IS NOT NULL
        GROUP BY placa
        ORDER BY frequencia DESC
    """)
    
    columns = [column[0] for column in cursor.description]
    result = []
    
    for row in cursor.fetchall():
        row_dict = dict(zip(columns, row))
        # Converter datetime
        if row_dict['primeira_deteccao']:
            row_dict['primeira_deteccao'] = row_dict['primeira_deteccao'].isoformat()
        if row_dict['ultima_deteccao']:
            row_dict['ultima_deteccao'] = row_dict['ultima_deteccao'].isoformat()
        result.append(row_dict)
    
    cursor.close()
    conn.close()
    return result