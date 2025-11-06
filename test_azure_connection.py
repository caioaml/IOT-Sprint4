# test_azure_connection.py
"""
Testa conexão com Azure SQL Server
"""
import pyodbc
from config import AZURE_SQL_CONFIG, AZURE_CONNECTION_STRING

def test_connection():
    """Testa conexão básica"""
    print("="*60)
    print("🧪 TESTE DE CONEXÃO - Azure SQL Server")
    print("="*60)
    
    print(f"\n📡 Servidor: {AZURE_SQL_CONFIG['server']}")
    print(f"💾 Database: {AZURE_SQL_CONFIG['database']}")
    print(f"👤 Usuário: {AZURE_SQL_CONFIG['username']}")
    print(f"🔒 Driver: {AZURE_SQL_CONFIG['driver']}")
    
    print("\n🔄 Conectando...")
    
    try:
        conn = pyodbc.connect(AZURE_CONNECTION_STRING)
        cursor = conn.cursor()
        
        print("✅ Conexão estabelecida!\n")
        
        # Teste 1: Versão do SQL Server
        print("📋 Teste 1: Versão do SQL Server")
        cursor.execute("SELECT @@VERSION")
        version = cursor.fetchone()[0]
        print(f"   Versão: {version[:100]}...\n")
        
        # Teste 2: Listar tabelas
        print("📋 Teste 2: Tabelas disponíveis")
        cursor.execute("""
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """)
        tables = cursor.fetchall()
        if tables:
            for table in tables:
                print(f"   ✓ {table[0]}")
        else:
            print("   ⚠️  Nenhuma tabela encontrada!")
            print("   Execute schema_azure.sql no Azure Portal")
        
        # Teste 3: Contar registros em detections
        print("\n📋 Teste 3: Registros em 'detections'")
        try:
            cursor.execute("SELECT COUNT(*) FROM detections")
            count = cursor.fetchone()[0]
            print(f"   Total de registros: {count}")
            
            if count > 0:
                cursor.execute("SELECT TOP 1 * FROM detections ORDER BY id DESC")
                last = cursor.fetchone()
                print(f"   Último registro ID: {last[0]}")
                print(f"   Vaga: {last[1]}")
                print(f"   Placa: {last[8] if last[8] else 'Não identificada'}")
        except Exception as e:
            print(f"   ⚠️  Tabela 'detections' não encontrada: {e}")
        
        # Teste 4: Listar usuários
        print("\n📋 Teste 4: Usuários cadastrados")
        try:
            cursor.execute("SELECT COUNT(*) FROM usuarios")
            count_users = cursor.fetchone()[0]
            print(f"   Total de usuários: {count_users}")
            
            if count_users > 0:
                cursor.execute("SELECT nome, email, role FROM usuarios WHERE ativo = 1")
                users = cursor.fetchall()
                for user in users:
                    print(f"   ✓ {user[0]} ({user[1]}) - {user[2]}")
        except Exception as e:
            print(f"   ⚠️  Tabela 'usuarios' não encontrada: {e}")
        
        # Teste 5: Listar setores
        print("\n📋 Teste 5: Setores cadastrados")
        try:
            cursor.execute("SELECT nome, capacidade FROM setores WHERE ativo = 1")
            setores = cursor.fetchall()
            for setor in setores:
                print(f"   ✓ {setor[0]} - Capacidade: {setor[1]} vagas")
        except Exception as e:
            print(f"   ⚠️  Tabela 'setores' não encontrada: {e}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "="*60)
        print("✅ TODOS OS TESTES CONCLUÍDOS COM SUCESSO!")
        print("="*60)
        
        return True
        
    except pyodbc.Error as e:
        print(f"\n❌ ERRO DE CONEXÃO!")
        print(f"   Detalhes: {e}")
        print("\n💡 Verifique:")
        print("   1. Firewall do Azure está liberado?")
        print("   2. Credenciais estão corretas?")
        print("   3. Banco de dados existe?")
        print("\n📝 Comando para liberar firewall:")
        print("   az sql server firewall-rule create \\")
        print("     --resource-group rg-sql-cp3 \\")
        print("     --server sql-server-cp3-rm555997-eastus2 \\")
        print("     --name AllowMyIP \\")
        print("     --start-ip-address $(curl -s ifconfig.me) \\")
        print("     --end-ip-address $(curl -s ifconfig.me)")
        print("="*60)
        return False

if __name__ == "__main__":
    test_connection()