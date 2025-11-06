# migrate_to_azure.py
"""
Script para migrar dados do SQLite para Azure SQL Server
"""
import sqlite3
import pyodbc
from config import AZURE_CONNECTION_STRING

def migrate():
    """Migra dados do SQLite para Azure SQL"""
    
    print("="*60)
    print("🔄 MIGRAÇÃO: SQLite → Azure SQL Server")
    print("="*60)
    
    # Verificar se SQLite existe
    try:
        sqlite_conn = sqlite3.connect('detections.db')
        sqlite_cur = sqlite_conn.cursor()
    except Exception as e:
        print(f"❌ Erro ao abrir SQLite: {e}")
        return
    
    # Conectar Azure SQL
    try:
        azure_conn = pyodbc.connect(AZURE_CONNECTION_STRING)
        azure_cur = azure_conn.cursor()
        print("✅ Conectado ao Azure SQL Server")
    except Exception as e:
        print(f"❌ Erro ao conectar Azure SQL: {e}")
        sqlite_conn.close()
        return
    
    # Verificar se tabela existe no Azure
    try:
        azure_cur.execute("""
            SELECT COUNT(*) 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME = 'detections'
        """)
        if azure_cur.fetchone()[0] == 0:
            print("❌ Tabela 'detections' não existe no Azure SQL!")
            print("Execute schema_azure.sql primeiro!")
            return
    except Exception as e:
        print(f"❌ Erro ao verificar tabela: {e}")
        return
    
    # Buscar dados do SQLite
    try:
        sqlite_cur.execute("SELECT * FROM detections")
        rows = sqlite_cur.fetchall()
        print(f"📦 Encontrados {len(rows)} registros no SQLite")
    except Exception as e:
        print(f"❌ Erro ao ler SQLite: {e}")
        return
    
    if len(rows) == 0:
        print("⚠️  Nenhum registro para migrar")
        return
    
    # Migrar dados
    migrated = 0
    errors = 0
    
    print("🔄 Iniciando migração...")
    
    for row in rows:
        try:
            # row = (id, vaga_id, xmin, ymin, xmax, ymax, confidence, class, placa, ts_send, ts_received)
            azure_cur.execute("""
                INSERT INTO detections 
                (vaga_id, xmin, ymin, xmax, ymax, confidence, class, placa, ts_send, setor_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row[1],  # vaga_id
                row[2],  # xmin
                row[3],  # ymin
                row[4],  # xmax
                row[5],  # ymax
                row[6],  # confidence
                row[7],  # class
                row[8],  # placa
                row[9],  # ts_send
                1        # setor_id (padrão)
            ))
            migrated += 1
            
            if migrated % 100 == 0:
                print(f"  ⏳ {migrated} registros migrados...")
                
        except Exception as e:
            errors += 1
            print(f"  ⚠️  Erro no registro ID {row[0]}: {e}")
    
    # Commit
    try:
        azure_conn.commit()
        print(f"✅ Migração concluída!")
        print(f"   ✓ Migrados: {migrated}")
        print(f"   ✗ Erros: {errors}")
    except Exception as e:
        print(f"❌ Erro ao fazer commit: {e}")
        azure_conn.rollback()
    
    # Fechar conexões
    sqlite_cur.close()
    sqlite_conn.close()
    azure_cur.close()
    azure_conn.close()
    
    print("="*60)

if __name__ == "__main__":
    migrate()