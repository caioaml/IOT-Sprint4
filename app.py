# app.py
"""
MotoMap AI - Backend Flask com Azure SQL Server
"""
from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from datetime import datetime

# Importar configurações e funções de banco
from config import APP_CONFIG, TOTAL_VAGAS
from database import (
    init_database, test_connection,
    insert_detection, get_all_detections, get_latest_by_vaga, delete_all_detections,
    get_statistics, get_all_usuarios, get_all_setores,
    create_relatorio, get_all_relatorios,
    query_ocupacao_por_hora, query_placas_mais_frequentes
)

app = Flask(__name__)
CORS(app)

# Inicializar banco
print("="*60)
print("🚀 MotoMap AI - Iniciando Backend")
print("="*60)

if test_connection():
    init_database()
else:
    print("⚠️  Não foi possível conectar ao banco!")
    print("Execute schema_azure.sql no Azure Portal primeiro")

# =====================================================
# DASHBOARD HTML
# =====================================================

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MotoMap AI - Dashboard</title>
    <style>
        body {
            font-family: 'Courier New', monospace;
            background: #1e1e1e;
            color: #d4d4d4;
            padding: 20px;
            margin: 0;
        }
        h1 {
            color: #4ec9b0;
            text-align: center;
            margin-bottom: 30px;
        }
        .section {
            background: #252526;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 5px;
            border-left: 4px solid #4ec9b0;
        }
        h2 {
            color: #569cd6;
            margin-top: 0;
        }
        pre {
            background: #1e1e1e;
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
            border: 1px solid #3e3e42;
            font-size: 13px;
        }
        .stats {
            display: flex;
            gap: 20px;
            margin-bottom: 30px;
            flex-wrap: wrap;
        }
        .stat {
            background: #252526;
            padding: 15px 25px;
            border-radius: 5px;
            border-left: 4px solid #ce9178;
            flex: 1;
            min-width: 150px;
        }
        .stat-label {
            color: #858585;
            font-size: 12px;
            margin-bottom: 5px;
        }
        .stat-value {
            color: #ce9178;
            font-size: 24px;
            font-weight: bold;
        }
        .refresh-btn {
            background: #0e639c;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 3px;
            cursor: pointer;
            font-family: inherit;
            margin-bottom: 20px;
            margin-right: 10px;
        }
        .refresh-btn:hover {
            background: #1177bb;
        }
        .clear-btn {
            background: #c00;
        }
        .clear-btn:hover {
            background: #e00;
        }
        .badge {
            background: #4ec9b0;
            color: #1e1e1e;
            padding: 2px 8px;
            border-radius: 3px;
            font-size: 11px;
            font-weight: bold;
        }
    </style>
</head>
<body>
    <h1>🏍️ MotoMap AI - Dashboard <span class="badge">AZURE SQL</span></h1>
    
    <button class="refresh-btn" onclick="loadData()">🔄 Atualizar</button>
    <button class="refresh-btn clear-btn" onclick="clearData()">🗑️ Limpar Dados</button>
    
    <div class="stats">
        <div class="stat">
            <div class="stat-label">TOTAL DETECÇÕES</div>
            <div class="stat-value" id="total">-</div>
        </div>
        <div class="stat">
            <div class="stat-label">TOTAL VAGAS</div>
            <div class="stat-value" id="total_vagas">4</div>
        </div>
        <div class="stat">
            <div class="stat-label">VAGAS OCUPADAS</div>
            <div class="stat-value" id="vagas_ocupadas">-</div>
        </div>
    </div>

    <div class="section">
        <h2>📊 STATUS DAS VAGAS - SETOR 1</h2>
        <pre id="vagas-json">Carregando...</pre>
    </div>

    <div class="section">
        <h2>📋 ÚLTIMAS DETECÇÕES (20)</h2>
        <pre id="detections-json">Carregando...</pre>
    </div>

    <div class="section">
        <h2>📈 ESTATÍSTICAS</h2>
        <pre id="stats-json">Carregando...</pre>
    </div>

    <script>
        async function loadData() {
            try {
                const statsRes = await fetch('/api/stats');
                const stats = await statsRes.json();
                document.getElementById('stats-json').textContent = JSON.stringify(stats, null, 2);
                document.getElementById('total').textContent = stats.total || 0;
                document.getElementById('total_vagas').textContent = stats.total_vagas || 4;
                document.getElementById('vagas_ocupadas').textContent = stats.vagas_ocupadas || 0;

                const vagasRes = await fetch('/vagas');
                const vagas = await vagasRes.json();
                document.getElementById('vagas-json').textContent = JSON.stringify(vagas, null, 2);

                const detectRes = await fetch('/detections');
                const detections = await detectRes.json();
                document.getElementById('detections-json').textContent = JSON.stringify(detections.slice(0, 20), null, 2);
            } catch (error) {
                console.error('Erro:', error);
            }
        }

        async function clearData() {
            if (!confirm('Tem certeza que deseja limpar todos os dados?')) return;
            
            try {
                await fetch('/clear', { method: 'POST' });
                alert('Dados limpos com sucesso!');
                loadData();
            } catch (error) {
                alert('Erro ao limpar dados: ' + error);
            }
        }

        loadData();
        setInterval(loadData, 600000); // 10 minutos
    </script>
</body>
</html>
"""

# =====================================================
# ROTAS
# =====================================================

@app.route("/")
def home():
    """Dashboard principal"""
    return render_template_string(DASHBOARD_HTML)

@app.route("/detect", methods=["POST"])
def detect():
    """Recebe detecções do script de visão"""
    data = request.json or {}
    
    vaga_id = data.get("vaga_id")
    bbox = data.get("bbox")
    conf = data.get("confidence", 0.0)
    cls = data.get("class", "")
    placa = data.get("placa")
    ts_send = data.get("ts")
    usuario_id = data.get("usuario_id")
    setor_id = data.get("setor_id", 1)
    
    if not bbox or not vaga_id:
        return jsonify({"error": "bbox e vaga_id são obrigatórios"}), 400
    
    try:
        insert_detection(vaga_id, bbox, conf, cls, placa, ts_send, usuario_id, setor_id)
        return jsonify({
            "msg": "saved",
            "vaga_id": vaga_id,
            "placa": placa if placa else "não detectada"
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/vagas", methods=["GET"])
def vagas():
    """Status atual das vagas"""
    try:
        return jsonify(get_latest_by_vaga())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/detections", methods=["GET"])
def detections():
    """Lista todas detecções"""
    try:
        limit = request.args.get('limit', 200, type=int)
        return jsonify(get_all_detections(limit))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/stats", methods=["GET"])
def stats():
    """Estatísticas gerais"""
    try:
        return jsonify(get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/clear", methods=["POST"])
def clear():
    """Limpa banco de dados"""
    try:
        rows = delete_all_detections()
        return jsonify({"msg": f"{rows} registros deletados"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =====================================================
# NOVOS ENDPOINTS - INTEGRAÇÃO BD
# =====================================================

@app.route("/usuarios", methods=["GET"])
def usuarios():
    """Lista usuários"""
    try:
        return jsonify(get_all_usuarios())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/setores", methods=["GET"])
def setores():
    """Lista setores"""
    try:
        return jsonify(get_all_setores())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/relatorios", methods=["GET"])
def relatorios():
    """Lista relatórios"""
    try:
        limit = request.args.get('limit', 50, type=int)
        return jsonify(get_all_relatorios(limit))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/relatorio/gerar", methods=["POST"])
def gerar_relatorio():
    """Gera novo relatório"""
    try:
        data = request.json or {}
        setor_id = data.get('setor_id', 1)
        usuario_id = data.get('usuario_id', 1)
        
        relatorio_id = create_relatorio(setor_id, usuario_id)
        return jsonify({"msg": "Relatório gerado", "id": relatorio_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/analytics/ocupacao-hora", methods=["GET"])
def analytics_hora():
    """Analytics: Ocupação por hora"""
    try:
        return jsonify(query_ocupacao_por_hora())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/analytics/placas-frequentes", methods=["GET"])
def analytics_placas():
    """Analytics: Placas mais frequentes"""
    try:
        return jsonify(query_placas_mais_frequentes())
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =====================================================
# HEALTH CHECK
# =====================================================

@app.route("/health", methods=["GET"])
def health():
    """Verifica saúde da aplicação"""
    try:
        db_ok = test_connection()
        return jsonify({
            "status": "healthy" if db_ok else "unhealthy",
            "database": "connected" if db_ok else "disconnected",
            "timestamp": datetime.utcnow().isoformat()
        }), 200 if db_ok else 503
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 503

if __name__ == "__main__":
    print("="*60)
    print("✅ Backend iniciado com sucesso!")
    print("="*60)
    print(f"📊 Dashboard: http://{APP_CONFIG['host']}:{APP_CONFIG['port']}")
    print(f"📡 API: http://{APP_CONFIG['host']}:{APP_CONFIG['port']}/detect")
    print("="*60)
    app.run(**APP_CONFIG)