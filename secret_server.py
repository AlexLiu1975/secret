import sqlite3
from flask import Flask, request, jsonify, render_template
from datetime import datetime

app = Flask(__name__)
DB_NAME = "secret_official.sqlite"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS official_docs (
            doc_id TEXT PRIMARY KEY,
            assignee TEXT NOT NULL,
            job_number TEXT NOT NULL,
            storage_location TEXT,
            login_time TEXT NOT NULL,
            collection_time TEXT,
            is_collected INTEGER DEFAULT 0
        );
    """)
    conn.commit()
    conn.close()

# --- 新增：從資料庫查找承辦人職號的 API ---
@app.route('/api/get_job_number/<name>', methods=['GET'])
def get_job_number(name):
    conn = get_db_connection()
    # 查找該承辦人最近一次錄入的職號
    row = conn.execute("SELECT job_number FROM official_docs WHERE assignee = ? ORDER BY login_time DESC LIMIT 1", (name,)).fetchone()
    conn.close()
    if row:
        return jsonify({'job_number': row['job_number']})
    return jsonify({'job_number': None}), 404

@app.route('/')
def admin_page(): return render_template('doc_admin.html')

@app.route('/collect')
def collect_page(): return render_template('doc_collect.html')

@app.route('/api/doc_list', methods=['GET'])
def get_docs():
    conn = get_db_connection()
    docs = conn.execute("SELECT * FROM official_docs ORDER BY login_time DESC").fetchall()
    conn.close()
    return jsonify([dict(doc) for doc in docs])

@app.route('/api/add_doc', methods=['POST'])
def add_doc():
    data = request.json
    doc_id = data['doc_id'].strip()
    conn = get_db_connection()
    if conn.execute("SELECT doc_id FROM official_docs WHERE doc_id = ?", (doc_id,)).fetchone():
        conn.close()
        return jsonify({'message': f'❌ 文號 {doc_id} 已存在'}), 400
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("INSERT INTO official_docs (doc_id, assignee, job_number, storage_location, login_time) VALUES (?,?,?,?,?)",
                 (doc_id, data['assignee'].strip(), data['job_number'].strip(), data['storage_location'], now))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/api/collect_doc/<job_num>', methods=['POST'])
def collect_action(job_num):
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = get_db_connection()
    docs = conn.execute("SELECT doc_id, storage_location, assignee FROM official_docs WHERE job_number = ? AND is_collected = 0", (job_num,)).fetchall()
    if docs:
        conn.execute("UPDATE official_docs SET is_collected = 1, collection_time = ? WHERE job_number = ? AND is_collected = 0", (now, job_num))
        conn.commit()
        res = {'docs': [dict(d) for d in docs], 'name': docs[0]['assignee'], 'time': now}
        conn.close()
        return jsonify(res)
    conn.close()
    return jsonify({'message': '無待領公文'}), 404

@app.route('/api/toggle_doc/<doc_id>', methods=['POST'])
def toggle_doc(doc_id):
    conn = get_db_connection()
    # 先查詢目前的狀態
    doc = conn.execute("SELECT is_collected FROM official_docs WHERE doc_id = ?", (doc_id,)).fetchone()
    
    if doc:
        # 切換狀態：如果是 1 (已領取) 就變回 0 (待簽收)；反之亦然
        new_status = 0 if doc['is_collected'] == 1 else 1
        collection_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S') if new_status == 1 else None
        
        conn.execute("UPDATE official_docs SET is_collected = ?, collection_time = ? WHERE doc_id = ?", 
                     (new_status, collection_time, doc_id))
        conn.commit()
        conn.close()
        return jsonify({'status': 'success', 'new_status': new_status})
    
    conn.close()
    return jsonify({'message': '找不到該文號'}), 404

@app.route('/api/delete_doc/<doc_id>', methods=['DELETE'])
def delete_doc(doc_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM official_docs WHERE doc_id = ?", (doc_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/api/collect_by_job', methods=['POST'])
def collect_by_job():
    data = request.json
    job_num = data.get('job_number')
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn = get_db_connection()
    # 這裡必須包含 storage_location, assignee, job_number 以供前端顯示
    docs = conn.execute("SELECT doc_id, storage_location, assignee, job_number FROM official_docs WHERE job_number = ? AND is_collected = 0", (job_num,)).fetchall()
    
    if docs:
        conn.execute("UPDATE official_docs SET is_collected = 1, collection_time = ? WHERE job_number = ? AND is_collected = 0", (now, job_num))
        conn.commit()
        res = {
            'name': docs[0]['assignee'],
            'docs': [dict(d) for d in docs],
            'time': now
        }
        conn.close()
        return jsonify(res)
    conn.close()
    return jsonify({'message': '查無待領公文'}), 404

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5001, debug=True)