# run.py
"""
Script principal para iniciar o sistema MotoMap AI
"""
import sys
import subprocess
import os

def check_dependencies():
    """Verifica se dependências estão instaladas"""
    print("🔍 Verificando dependências...")
    
    required = ['flask', 'pyodbc', 'cv2', 'easyocr', 'requests']
    missing = []
    
    for module in required:
        try:
            if module == 'cv2':
                __import__('cv2')
            else:
                __import__(module)
        except ImportError:
            missing.append(module)
    
    if missing:
        print(f"❌ Dependências faltando: {', '.join(missing)}")
        print("Execute: pip install -r requirements.txt")
        return False
    
    print("✅ Todas dependências instaladas!")
    return True

def check_azure_connection():
    """Testa conexão com Azure"""
    print("\n🔍 Testando conexão com Azure SQL...")
    
    try:
        from database import test_connection
        if test_connection():
            print("✅ Conexão com Azure OK!")
            return True
        else:
            print("❌ Falha na conexão com Azure")
            return False
    except Exception as e:
        print(f"❌ Erro: {e}")
        return False

def run_backend():
    """Inicia o backend Flask"""
    print("\n🚀 Iniciando backend...")
    print("="*60)
    
    try:
        subprocess.run([sys.executable, 'app.py'])
    except KeyboardInterrupt:
        print("\n\n👋 Backend encerrado pelo usuário")
    except Exception as e:
        print(f"❌ Erro ao iniciar backend: {e}")

def main():
    """Função principal"""
    print("="*60)
    print("🏍️  MOTOMAP AI - Sistema de Inicialização")
    print("="*60)
    
    # Verificar dependências
    if not check_dependencies():
        sys.exit(1)
    
    # Testar Azure
    if not check_azure_connection():
        print("\n⚠️  Aviso: Problema na conexão com Azure")
        print("Execute: python test_azure_connection.py para mais detalhes")
        
        response = input("\nDeseja continuar mesmo assim? (s/n): ")
        if response.lower() != 's':
            sys.exit(1)
    
    # Iniciar backend
    run_backend()

if __name__ == "__main__":
    main()