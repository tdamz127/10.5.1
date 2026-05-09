import time
import hmac
import hashlib
import requests
import json
import os
import sqlite3
import threading
import calendar
import math
from urllib.parse import urlencode
from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, jsonify, request, session, redirect, url_for

# ================= CẤU HÌNH =================
API_KEY = 'mx0vglH9vMx8PwtX2S'
SECRET_KEY = '22f584cf48604373adf421121e250cff'
TELEGRAM_BOT_TOKEN = '8799582116:AAFqLuau-VT7plfmLLatMSRIXC0VZoFyU6o'
TELEGRAM_CHAT_ID = '-5143572922'

SYMBOLS = ['BTCUSDT']
WEB_PORT = 5002

VND_RATE_URL = "https://script.googleusercontent.com/macros/echo?user_content_key=AWDtjMUYBOs0u52ejnIVcNNe9W_cai9xofRm-kZRQUXvlccJYkMkNDxayf4gsncaB3VM15huBEvv5QFbLC-PO7jm5Q--0hwHyyfFiTOvrDz2JyRbxwoGDG9h6AQGaLnWajiDyYs50WeyXYndNqU0Onixda0G7h8OaASczJiX97Wf6pSwbmvEZDhBmXGNL1kXU9CNp7gKI7aMk1NkkEeJYPhOBwnVgK5C8EOCikagJjb6EjfmP8ZOv6R6fbyK0rekS3S3EVsj_NJoRsM8RZ080mtILI7WL9E86A&lib=MbMvR4wUVCiNQn5B2zVU2mRrYuttkIwGl"
PASSWORD_FILE = 'password.txt'
# ============================================

BASE_URL = 'https://api.mexc.com'
DB_FILE = 'trades.db'
TZ_UTC7 = timezone(timedelta(hours=7))

cached_vnd_rate = 25500
last_rate_fetch = 0

app = Flask(__name__)
app.secret_key = 'mexc_5002_secret_key_doi_thanh_chuoi_ngau_nhien'

app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=365)
app.config['SESSION_COOKIE_NAME'] = 'mexc_dashboard_session_5002'
app.config['SESSION_REFRESH_EACH_REQUEST'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

def get_password():
    if not os.path.exists(PASSWORD_FILE):
        with open(PASSWORD_FILE, 'w') as f:
            f.write('admin123')
    with open(PASSWORD_FILE, 'r') as f:
        return f.read().strip()

@app.before_request
def require_login():
    session.permanent = True
    if request.endpoint and request.endpoint != 'login' and not request.endpoint.startswith('static'):
        if not session.get('logged_in'):
            return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        pwd = request.form.get('password')
        if pwd == get_password():
            session.permanent = True
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            error = '❌ Mật khẩu không chính xác!'
            
    return f'''
    <!DOCTYPE html>
    <html lang="vi">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Đăng nhập MEXC Bot</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-gray-50 flex items-center justify-center h-screen px-4">
        <div class="bg-white p-6 md:p-8 rounded-xl shadow-lg border border-gray-100 w-full max-w-sm">
            <div class="text-center mb-6">
                <div class="inline-flex items-center justify-center w-12 h-12 bg-blue-100 rounded-full mb-3">
                    <svg class="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"></path></svg>
                </div>
                <h2 class="text-xl font-bold text-gray-800">MEXC Trading Bot</h2>
                <p class="text-sm text-gray-500 mt-1">Vui lòng đăng nhập để tiếp tục</p>
            </div>
            {"<div class='bg-red-50 text-red-600 text-sm p-3 rounded-lg mb-4 text-center font-medium'>" + error + "</div>" if error else ""}
            <form method="POST">
                <div class="mb-5">
                    <label class="block text-xs font-bold text-gray-600 mb-2 uppercase">Mật khẩu truy cập</label>
                    <input type="password" name="password" placeholder="Nhập mật khẩu..." class="w-full px-4 py-2.5 bg-gray-50 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white transition" required autofocus>
                </div>
                <button type="submit" class="w-full bg-blue-600 text-white font-bold py-2.5 px-4 rounded-lg hover:bg-blue-700 transition shadow-sm">Đăng Nhập</button>
            </form>
        </div>
    </body>
    </html>
    '''

def get_vnd_rate():
    global cached_vnd_rate, last_rate_fetch
    now = time.time()
    if now - last_rate_fetch > 3600:
        try:
            resp = requests.get(VND_RATE_URL, timeout=5)
            data = resp.json()
            if data.get('status') == 'success':
                cached_vnd_rate = data['rate']
                last_rate_fetch = now
        except:
            pass
    return cached_vnd_rate

def get_account_balances():
    endpoint = '/api/v3/account'
    params = {'timestamp': int(time.time() * 1000)}
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    try:
        response = requests.get(full_url, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json().get('balances', [])
    except:
        pass
    return []

def get_open_orders(symbol):
    endpoint = '/api/v3/openOrders'
    params = {'symbol': symbol, 'timestamp': int(time.time() * 1000)}
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    try:
        response = requests.get(full_url, headers=headers, timeout=10)
        return response.json() if response.status_code == 200 else []
    except:
        return []

def get_mexc_order(symbol, order_id):
    endpoint = '/api/v3/order'
    params = {'symbol': symbol, 'orderId': str(order_id), 'timestamp': int(time.time() * 1000)}
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    try:
        response = requests.get(full_url, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json()
    except:
        pass
    return None

def cancel_mexc_order(symbol, order_id):
    endpoint = '/api/v3/order'
    params = {'symbol': symbol, 'orderId': str(order_id), 'timestamp': int(time.time() * 1000)}
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    
    try:
        response = requests.delete(full_url, headers=headers, timeout=10)
        return response.json()
    except:
        return None

def create_mexc_order(symbol, side, quantity, price):
    endpoint = '/api/v3/order'
    qty_str = f"{quantity:.8f}".rstrip('0').rstrip('.')
    if not qty_str: qty_str = "0"
    
    price_str = f"{price:.8f}".rstrip('0').rstrip('.')
    
    params = {
        'symbol': symbol,
        'side': side,
        'type': 'LIMIT',
        'quantity': qty_str,
        'price': price_str,
        'timestamp': int(time.time() * 1000)
    }
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    
    try:
        response = requests.post(full_url, headers=headers, timeout=10)
        return response.json()
    except:
        return None

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS trades
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  order_id TEXT UNIQUE,
                  symbol TEXT,
                  action TEXT,
                  price REAL,
                  qty REAL,
                  quote_qty REAL,
                  profit REAL DEFAULT 0,
                  timestamp DATETIME)''')
    try:
        c.execute('ALTER TABLE trades ADD COLUMN profit REAL DEFAULT 0')
    except:
        pass
    
    c.execute('''CREATE TABLE IF NOT EXISTS order_links
                 (sell_order_id TEXT PRIMARY KEY,
                  buy_order_id TEXT)''')
                  
    c.execute('''CREATE TABLE IF NOT EXISTS cleared_orders
                 (order_id TEXT PRIMARY KEY)''')

    c.execute('''CREATE TABLE IF NOT EXISTS auto_sell_configs
                 (buy_order_id TEXT PRIMARY KEY,
                  symbol TEXT,
                  sell_price REAL,
                  split_count INTEGER,
                  price_step REAL)''')
                 
    try:
        c.execute("SELECT order_id, symbol, action, price, qty, quote_qty, profit, timestamp FROM trades WHERE order_id LIKE '%_%'")
        old_rows = c.fetchall()
        if old_rows:
            merged = {}
            for row in old_rows:
                oid = str(row[0])
                base_id = oid.split('_')[0]
                action = row[2]
                key = f"{base_id}_{action}"
                
                if key not in merged:
                    merged[key] = {
                        'order_id': base_id, 'symbol': row[1], 'action': action,
                        'qty': 0.0, 'quote_qty': 0.0, 'profit': 0.0, 'timestamp': row[7]
                    }
                merged[key]['qty'] += float(row[4])
                merged[key]['quote_qty'] += float(row[5])
                merged[key]['profit'] += float(row[6]) if row[6] else 0.0
                
                if str(row[7]) > str(merged[key]['timestamp']):
                    merged[key]['timestamp'] = row[7]
            
            for v in merged.values():
                avg_price = v['quote_qty'] / v['qty'] if v['qty'] > 0 else 0
                c.execute('''INSERT OR REPLACE INTO trades (order_id, symbol, action, price, qty, quote_qty, profit, timestamp)
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                          (v['order_id'], v['symbol'], v['action'], avg_price, v['qty'], v['quote_qty'], v['profit'], v['timestamp']))
            
            for row in old_rows:
                c.execute("DELETE FROM trades WHERE order_id = ?", (row[0],))
    except Exception as e:
        pass
    
    conn.commit()
    conn.close()

def save_trade_to_db(order_id, symbol, action, price, qty, quote_qty, profit=0.0, trade_time_ms=None):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    if trade_time_ms:
        dt = datetime.fromtimestamp(trade_time_ms / 1000.0, tz=TZ_UTC7)
    else:
        dt = datetime.now(TZ_UTC7)
    trade_time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
    
    c.execute('''INSERT OR REPLACE INTO trades 
                 (order_id, symbol, action, price, qty, quote_qty, profit, timestamp) 
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', 
              (order_id, symbol, action, price, qty, quote_qty, profit, trade_time_str))
    conn.commit()
    conn.close()

def calculate_profit(symbol, sell_qty, sell_price, order_id=None):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    buy_price = None
    if order_id:
        c.execute('''SELECT buy_order_id FROM order_links WHERE sell_order_id = ?''', (order_id,))
        link = c.fetchone()
        if link:
            c.execute('''SELECT price FROM trades WHERE order_id = ? AND action = 'BUY' ''', (link[0],))
            res = c.fetchone()
            if res:
                buy_price = res[0]
                
    if not buy_price:
        c.execute('''SELECT price, qty FROM trades WHERE symbol = ? AND action = 'BUY' ORDER BY ABS(qty - ?) ASC, timestamp DESC LIMIT 1''', (symbol, sell_qty))
        res = c.fetchone()
        if res: 
            b_price, b_qty = res
            if abs(b_qty - sell_qty) < (sell_qty * 0.001):
                buy_price = b_price
        
    conn.close()
    
    if buy_price:
        profit = (sell_price - buy_price) * sell_qty
        return profit, buy_price
    return 0.0, None

def fix_profits():
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        c.execute('SELECT * FROM trades ORDER BY timestamp ASC')
        all_trades = c.fetchall()
        
        c.execute('SELECT sell_order_id, buy_order_id FROM order_links')
        link_map = {str(row['sell_order_id']): str(row['buy_order_id']) for row in c.fetchall()}
        
        c.execute('SELECT order_id FROM cleared_orders')
        cleared_set = set(str(row['order_id']) for row in c.fetchall())
        
        buys = []
        updates = []
        
        for t in all_trades:
            if t['action'] == 'BUY':
                buys.append({
                    'order_id': str(t['order_id']),
                    'symbol': t['symbol'],
                    'price': t['price'],
                    'qty': round(t['qty'], 8),
                    'remaining_qty': 0.0 if str(t['order_id']) in cleared_set else round(t['qty'], 8)
                })
            elif t['action'] == 'SELL':
                sell_qty = round(t['qty'], 8)
                sym = t['symbol']
                order_id = str(t['order_id'])
                target_buy_id = link_map.get(order_id)
                
                best_buy = None
                if target_buy_id:
                    for b in buys:
                        if b['order_id'] == target_buy_id:
                            best_buy = b
                            break
                if not best_buy:
                    possible_buys = [b for b in buys if b['symbol'] == sym and b['remaining_qty'] > 0.00000001]
                    if possible_buys:
                        valid_buys = [b for b in possible_buys if abs(b['remaining_qty'] - sell_qty) < 1e-7]
                        if valid_buys:
                            best_buy = valid_buys[0]
                            
                if best_buy:
                    best_buy['remaining_qty'] -= sell_qty
                    real_profit = (t['price'] - best_buy['price']) * sell_qty
                    updates.append((real_profit, order_id))
                else:
                    updates.append((0.0, order_id))
        
        for profit, order_id in updates:
            c.execute("UPDATE trades SET profit = ? WHERE order_id = ?", (profit, order_id))
            
        conn.commit()
        conn.close()
    except Exception as e:
        print("Lỗi fix profit:", e)

def get_matched_trades_for_web(page=1, per_page=100):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row 
    c = conn.cursor()
    c.execute('SELECT * FROM trades ORDER BY timestamp ASC')
    all_trades = c.fetchall()
    
    c.execute('SELECT sell_order_id, buy_order_id FROM order_links')
    links = c.fetchall()
    link_map = {str(row['sell_order_id']): str(row['buy_order_id']) for row in links}
    
    c.execute('SELECT order_id FROM cleared_orders')
    cleared_set = set(str(row['order_id']) for row in c.fetchall())

    c.execute('SELECT * FROM auto_sell_configs')
    auto_sells = {str(row['buy_order_id']): dict(row) for row in c.fetchall()}
    
    conn.close()

    buy_groups = []
    standalone_sells = []

    open_orders_cache = {}
    for sym in SYMBOLS:
        open_orders_cache[sym] = get_open_orders(sym)

    def format_date(date_str):
        try:
            return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S').strftime('%d/%m/%Y %H:%M:%S')
        except:
            return date_str

    current_dt = datetime.now(TZ_UTC7)
    today_str = current_dt.strftime('%Y-%m-%d')
    month_str = current_dt.strftime('%Y-%m')
    
    if current_dt.month == 1:
        prev_month = 12
        prev_year = current_dt.year - 1
    else:
        prev_month = current_dt.month - 1
        prev_year = current_dt.year
        
    prev_month_str = f"{prev_year}-{prev_month:02d}"
    days_in_prev_month = calendar.monthrange(prev_year, prev_month)[1]
    
    cutoff_dt = current_dt - timedelta(days=365)
    cutoff_str = cutoff_dt.strftime('%Y-%m-%d 00:00:00')
    
    rate = get_vnd_rate()

    stats = {
        'today': 0.0, 
        'this_month': 0.0, 
        'last_month': 0.0,
        'last_month_avg': 0.0,
        'all_time': 0.0, 
        'daily_avg': 0.0, 
        'projected': 0.0, 
        'vnd_rate': rate, 
        'expected_sells_usdt': 0.0,
        'current_month': current_dt.month,
        'prev_month': prev_month
    }

    for trade in all_trades:
        t = dict(trade)
        t['formatted_time'] = format_date(t['timestamp'])

        if t['action'] == 'SELL' and t['profit'] is not None:
            p = t['profit']
            stats['all_time'] += p
            if t['timestamp'].startswith(today_str): stats['today'] += p
            if t['timestamp'].startswith(month_str): stats['this_month'] += p
            if t['timestamp'].startswith(prev_month_str): stats['last_month'] += p

        if t['action'] == 'BUY':
            is_cleared = str(t['order_id']) in cleared_set
            buy_groups.append({
                'order_id': str(t['order_id']),
                'symbol': t['symbol'],
                'buy_time': t['formatted_time'],
                'buy_price': t['price'],
                'buy_qty': round(t['qty'], 8),
                'buy_usdt': t['price'] * t['qty'],
                'remaining_qty': 0.0 if is_cleared else round(t['qty'], 8),
                'sells': [],
                'is_pending_buy': False,
                'sort_time': t['timestamp'],
                'auto_sell': None
            })
        else:
            sell_qty = round(t['qty'], 8)
            sym = t['symbol']
            target_buy_id = link_map.get(str(t['order_id']))
            best_buy = None
            
            if target_buy_id:
                for b in buy_groups:
                    if b['order_id'] == target_buy_id:
                        best_buy = b
                        break
            
            if not best_buy:
                possible_buys = [b for b in buy_groups if b['symbol'] == sym and b['remaining_qty'] > 0.00000001]
                if possible_buys:
                    valid_buys = [b for b in possible_buys if abs(b['remaining_qty'] - sell_qty) < 1e-7]
                    if valid_buys:
                        best_buy = valid_buys[0]
                            
            if best_buy:
                best_buy['remaining_qty'] = round(best_buy['remaining_qty'] - sell_qty, 8)
                best_buy['sells'].append({
                    'order_id': t['order_id'],
                    'sell_time': t['formatted_time'],
                    'sell_price': t['price'],
                    'sell_qty': sell_qty,
                    'sell_usdt': t['price'] * sell_qty,
                    'profit': t['profit'],
                    'est_profit': None,
                    'is_pending': False,
                    'is_auto_sell': False
                })
            else:
                standalone_sells.append({
                    'order_id': None,
                    'symbol': sym,
                    'buy_time': '-',
                    'buy_price': 0,
                    'buy_qty': sell_qty,
                    'buy_usdt': 0,
                    'remaining_qty': 0,
                    'sells': [{'order_id': t['order_id'], 'sell_time': t['formatted_time'], 'sell_price': t['price'], 'sell_qty': sell_qty, 'sell_usdt': t['price'] * sell_qty, 'profit': t['profit'], 'est_profit': None, 'is_pending': False, 'is_auto_sell': False}],
                    'is_pending_buy': False,
                    'sort_time': t['timestamp'],
                    'auto_sell': None
                })

    for sym, orders in open_orders_cache.items():
        for o in orders:
            dt = datetime.fromtimestamp(int(o['time']) / 1000.0, tz=TZ_UTC7)
            sort_time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            
            orig_qty_full = round(float(o.get('origQty', 0)), 8)
            executed_qty = round(float(o.get('executedQty', 0)), 8)
            pending_qty = round(orig_qty_full - executed_qty, 8)
            
            if pending_qty <= 0:
                continue
                
            price = float(o['price'])
            usdt_val = price * pending_qty

            status_text = '⏳ Đang chờ khớp'
            if executed_qty > 0 and orig_qty_full > 0:
                pct = round((executed_qty / orig_qty_full) * 100, 2)
                side_str = "mua" if o['side'] == 'BUY' else "bán"
                status_text = f'⏳ Chờ khớp (Đã {side_str} {pct}%)'

            if o['side'] == 'BUY':
                auto_cfg = auto_sells.get(str(o['orderId']), None)
                sells_list = []
                
                # TẠO LƯỚI BÁN ẢO ĐỂ HIỂN THỊ LÊN UI NẾU CÓ HẸN BÁN
                if auto_cfg:
                    cfg_sell_price = float(auto_cfg['sell_price'])
                    cfg_count = int(auto_cfg['split_count'])
                    cfg_step = float(auto_cfg['price_step'])
                    base_sell_qty = math.floor((pending_qty / cfg_count) * 100000000) / 100000000.0
                    for i in range(cfg_count):
                        p = cfg_sell_price + (i * cfg_step)
                        q = base_sell_qty if i < cfg_count - 1 else round(pending_qty - base_sell_qty * (cfg_count - 1), 8)
                        sells_list.append({
                            'order_id': f"auto_{i}",
                            'sell_time': '⏱ Sẽ tự bán',
                            'sell_price': p,
                            'sell_qty': q,
                            'sell_usdt': p * q,
                            'profit': None,
                            'est_profit': (p - price) * q,
                            'is_pending': True,
                            'is_auto_sell': True
                        })
                
                buy_groups.append({
                    'order_id': str(o['orderId']),
                    'symbol': sym,
                    'buy_time': status_text,
                    'buy_price': price,
                    'buy_qty': pending_qty,
                    'buy_usdt': usdt_val,
                    'remaining_qty': pending_qty,
                    'sells': sells_list,
                    'is_pending_buy': True,
                    'sort_time': sort_time_str,
                    'auto_sell': auto_cfg
                })
            elif o['side'] == 'SELL':
                stats['expected_sells_usdt'] += usdt_val
                
                target_buy_id = link_map.get(str(o['orderId']))
                best_buy = None
                
                if target_buy_id:
                    for b in buy_groups:
                        if b['order_id'] == target_buy_id:
                            best_buy = b
                            break
                            
                if not best_buy:
                    possible_buys = [b for b in buy_groups if b['symbol'] == sym and b['remaining_qty'] > 0.00000001]
                    if possible_buys:
                        valid_buys = [b for b in possible_buys if abs(b['remaining_qty'] - pending_qty) < 1e-7]
                        if valid_buys:
                            best_buy = valid_buys[0]
                                
                if best_buy:
                    best_buy['remaining_qty'] = round(best_buy['remaining_qty'] - pending_qty, 8)
                    best_buy['sells'].append({
                        'order_id': o['orderId'],
                        'sell_time': status_text,
                        'sell_price': price,
                        'sell_qty': pending_qty,
                        'sell_usdt': usdt_val,
                        'profit': None,
                        'est_profit': (price - best_buy['buy_price']) * pending_qty,
                        'is_pending': True,
                        'is_auto_sell': False
                    })
                else:
                    standalone_sells.append({
                        'order_id': None,
                        'symbol': sym,
                        'buy_time': '-',
                        'buy_price': 0,
                        'buy_qty': pending_qty,
                        'buy_usdt': 0,
                        'remaining_qty': 0,
                        'sells': [{'order_id': o['orderId'], 'sell_time': status_text, 'sell_price': price, 'sell_qty': pending_qty, 'sell_usdt': usdt_val, 'profit': None, 'est_profit': None, 'is_pending': True, 'is_auto_sell': False}],
                        'is_pending_buy': False,
                        'sort_time': sort_time_str,
                        'auto_sell': None
                    })

    stats['daily_avg'] = stats['this_month'] / current_dt.day
    stats['projected'] = stats['daily_avg'] * calendar.monthrange(current_dt.year, current_dt.month)[1]
    stats['last_month_avg'] = stats['last_month'] / days_in_prev_month

    all_groups = buy_groups + standalone_sells
    filtered_groups = []
    
    for x in all_groups:
        if 'sells' in x and x['sells']:
            x['sells'].sort(key=lambda s: float(s.get('sell_price', 0)))
            
        is_active = x.get('is_pending_buy') or x.get('remaining_qty', 0) > 0.000001 or any(s.get('is_pending') for s in x.get('sells', []))
        if is_active or x['sort_time'] >= cutoff_str:
            filtered_groups.append(x)

    def get_sort_priority(x):
        if x.get('is_pending_buy'): return 3
        if x.get('remaining_qty', 0) > 0.000001: return 2
        if any(s.get('is_pending') for s in x.get('sells', [])): return 2
        return 1

    def sort_key(x):
        priority = get_sort_priority(x)
        if priority == 3:
            return (priority, -float(x.get('buy_price', 0)), x.get('sort_time', ''))
        else:
            return (priority, 0.0, x.get('sort_time', ''))

    filtered_groups.sort(key=sort_key, reverse=True)

    total_items = len(filtered_groups)
    total_pages = math.ceil(total_items / per_page) if total_items > 0 else 1
    
    if page < 1: page = 1
    if page > total_pages: page = total_pages
    
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    
    paginated_groups = filtered_groups[start_idx:end_idx]

    pagination_data = {
        'current_page': page,
        'total_pages': total_pages,
        'total_items': total_items,
        'has_prev': page > 1,
        'has_next': page < total_pages
    }

    return {'trades': paginated_groups, 'stats': stats, 'pagination': pagination_data}

def format_price(price):
    formatted = f"{price:,.8f}"
    if '.' in formatted: formatted = formatted.rstrip('0').rstrip('.')
    return formatted

def send_telegram(message):
    try: requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
    except: pass

def get_my_trades(symbol, start_time=None, end_time=None, limit=1000): 
    endpoint = '/api/v3/myTrades'
    params = {'symbol': symbol, 'timestamp': int(time.time() * 1000), 'limit': limit}
    
    if start_time: params['startTime'] = int(start_time)
    if end_time: params['endTime'] = int(end_time)
        
    query_string = urlencode(params)
    signature = hmac.new(SECRET_KEY.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
    full_url = f"{BASE_URL}{endpoint}?{query_string}&signature={signature}"
    headers = {'X-MEXC-APIKEY': API_KEY}
    try:
        response = requests.get(full_url, headers=headers, timeout=10)
        return response.json() if response.status_code == 200 else []
    except:
        return []

def sync_historical_orders():
    print("🔄 Đang đồng bộ lịch sử 1 năm (chia tuần để lách luật MEXC)...")
    now_ts = int(time.time() * 1000)
    day_ms = 24 * 60 * 60 * 1000
    
    for symbol in SYMBOLS:
        grouped_orders = {}
        for i in range(62):
            end_time = now_ts - (i * 6 * day_ms)
            start_time = end_time - (6 * day_ms)
            
            trades = get_my_trades(symbol, start_time=start_time, end_time=end_time, limit=1000)
            
            if isinstance(trades, list):
                for trade in trades:
                    order_id = trade['orderId']
                    trade_time = int(trade['time'])
                    if order_id not in grouped_orders:
                        grouped_orders[order_id] = {'isBuyer': trade['isBuyer'], 'qty': 0.0, 'quoteQty': 0.0, 'last_time': trade_time}
                    grouped_orders[order_id]['qty'] += float(trade['qty'])
                    grouped_orders[order_id]['quoteQty'] += float(trade['quoteQty'])
                    if trade_time > grouped_orders[order_id]['last_time']:
                        grouped_orders[order_id]['last_time'] = trade_time
            time.sleep(0.5) 

        orders_list = [{'order_id': k, **v} for k, v in grouped_orders.items()]
        recent_orders = sorted(orders_list, key=lambda x: x['last_time']) 
        
        for o in recent_orders:
            total_qty = round(o['qty'], 8)
            total_quote_qty = round(o['quoteQty'], 8)
            avg_price = total_quote_qty / total_qty if total_qty > 0 else 0
            action = "BUY" if o['isBuyer'] else "SELL"
            profit = 0.0
            if action == "SELL":
                profit, _ = calculate_profit(symbol, total_qty, avg_price, o['order_id'])
            save_trade_to_db(o['order_id'], symbol, action, avg_price, total_qty, total_quote_qty, profit, trade_time_ms=o['last_time'])
            
    print("🔄 Đang tính toán và hiệu chỉnh lại Lợi Nhuận cực chuẩn...")
    fix_profits()
    print("✅ Đồng bộ lịch sử hoàn tất!")

def bot_loop():
    get_vnd_rate()
    sync_historical_orders()
    get_password() 
    
    print("🤖 Bot đang theo dõi lệnh khớp...")
    last_trade_times = {symbol: int(time.time() * 1000) for symbol in SYMBOLS}
    send_telegram(f"🟢 <b>Bot Spot MEXC đã khởi động!</b>\nĐã đồng bộ giao dịch 1 năm. Tỷ giá VND: {cached_vnd_rate:,.0f}đ")

    while True:
        try:
            for symbol in SYMBOLS:
                trades = get_my_trades(symbol, limit=50)
                max_time_in_this_check = last_trade_times[symbol]
                new_trades = []

                for trade in trades:
                    trade_time = int(trade['time'])
                    if trade_time > last_trade_times[symbol]:
                        new_trades.append(trade)
                        if trade_time > max_time_in_this_check:
                            max_time_in_this_check = trade_time

                has_new_trade = False

                if new_trades:
                    order_ids = set(t['orderId'] for t in new_trades)
                    for oid in order_ids:
                        order_info = get_mexc_order(symbol, oid)
                        
                        if order_info:
                            total_qty = float(order_info.get('executedQty', 0))
                            total_quote_qty = float(order_info.get('cummulativeQuoteQty', 0))
                            if total_qty <= 0: continue
                            
                            avg_price = total_quote_qty / total_qty
                            action = "BUY" if order_info['side'] == 'BUY' else "SELL"
                            trade_time_ms = int(order_info.get('updateTime', max_time_in_this_check))
                            
                            conn = sqlite3.connect(DB_FILE)
                            c = conn.cursor()
                            c.execute("SELECT qty FROM trades WHERE order_id = ?", (str(oid),))
                            row = c.fetchone()
                            conn.close()
                            
                            old_qty = row[0] if row else 0.0
                            qty_diff = total_qty - old_qty
                            
                            if qty_diff > 1e-8:
                                has_new_trade = True
                                price_str = format_price(avg_price)
                                
                                if action == "BUY":
                                    orig_qty = float(order_info.get('origQty', 0))
                                    is_fully_filled = (orig_qty > 0 and total_qty >= orig_qty * 0.999)

                                    msg = f"✅ <b>LỆNH MUA KHỚP!</b> 🟢\n🔹 Giá: {price_str}\n🔹 Đã khớp: {total_qty}\n🔹 Tổng: ~{total_quote_qty:,.2f} USDT"
                                    if row: msg = f"⏳ <b>MUA KHỚP THÊM (Lệnh bị chia nhỏ)!</b> 🟢\n🔹 Giá TB: {price_str}\n🔹 Tổng khớp hiện tại: {total_qty}\n🔹 Tổng tiền: ~{total_quote_qty:,.2f} USDT"
                                    
                                    if is_fully_filled:
                                        msg += "\n🎯 <i>Lệnh mua đã khớp hoàn toàn (100%)</i>"

                                    save_trade_to_db(oid, symbol, action, avg_price, total_qty, total_quote_qty, trade_time_ms=trade_time_ms)
                                    send_telegram(msg)

                                    if is_fully_filled:
                                        conn = sqlite3.connect(DB_FILE)
                                        c = conn.cursor()
                                        c.execute("SELECT * FROM auto_sell_configs WHERE buy_order_id = ?", (str(oid),))
                                        auto_cfg = c.fetchone()
                                        if auto_cfg:
                                            cfg_sell_price, cfg_count, cfg_step = auto_cfg[2], auto_cfg[3], auto_cfg[4]
                                            msg_auto = f"⚡️ <b>KÍCH HOẠT HẸN BÁN TỰ ĐỘNG</b>\n🔹 Lệnh mua gốc: {oid}\n🔹 Chia: {cfg_count} đơn (Giá bắt đầu: {cfg_sell_price})"
                                            send_telegram(msg_auto)
                                            
                                            base_sell_qty = math.floor((orig_qty / cfg_count) * 100000000) / 100000000.0
                                            success_auto = 0
                                            for i in range(cfg_count):
                                                p = cfg_sell_price + (i * cfg_step)
                                                q = base_sell_qty if i < cfg_count - 1 else (orig_qty - base_sell_qty * (cfg_count - 1))
                                                res = create_mexc_order(symbol, 'SELL', q, p)
                                                if res and 'orderId' in res:
                                                    success_auto += 1
                                                    c.execute("INSERT OR REPLACE INTO order_links (sell_order_id, buy_order_id) VALUES (?, ?)", (str(res['orderId']), str(oid)))
                                                time.sleep(0.1)
                                            
                                            c.execute("DELETE FROM auto_sell_configs WHERE buy_order_id = ?", (str(oid),))
                                            send_telegram(f"✅ Đã tự động rải xong {success_auto}/{cfg_count} lệnh bán!")
                                        conn.commit()
                                        conn.close()

                                else:
                                    profit, matched_buy_price = calculate_profit(symbol, total_qty, avg_price, oid)
                                    vnd_profit = profit * cached_vnd_rate
                                    profit_str = f"Lãi: +{profit:,.2f} USDT (~{vnd_profit:,.0f}đ) 🤑" if profit > 0 else f"Lỗ: {profit:,.2f} USDT (~{vnd_profit:,.0f}đ) 🥶"
                                    buy_price_str = format_price(matched_buy_price) if matched_buy_price else 'Không rõ'
                                    
                                    msg = f"✅ <b>LỆNH BÁN KHỚP!</b> 🔴\n🔹 Giá TB: {price_str}\n🔹 Đã khớp: {total_qty}\n🔹 Tổng: ~{total_quote_qty:,.2f} USDT\n🔹 Khớp giá mua: ~{buy_price_str}\n👉 <b>{profit_str}</b>"
                                    if row: msg = f"⏳ <b>BÁN KHỚP THÊM (Lệnh bị chia nhỏ)!</b> 🔴\n🔹 Giá TB: {price_str}\n🔹 Tổng khớp hiện tại: {total_qty}\n🔹 Tổng tiền: ~{total_quote_qty:,.2f} USDT\n👉 <b>{profit_str}</b>"
                                    
                                    save_trade_to_db(oid, symbol, action, avg_price, total_qty, total_quote_qty, profit, trade_time_ms=trade_time_ms)
                                    send_telegram(msg)
                        else:
                            group_qty = sum(float(t['qty']) for t in new_trades if t['orderId'] == oid)
                            group_quote = sum(float(t['quoteQty']) for t in new_trades if t['orderId'] == oid)
                            sample_trade = next(t for t in new_trades if t['orderId'] == oid)
                            action = "BUY" if sample_trade['isBuyer'] else "SELL"
                            
                            conn = sqlite3.connect(DB_FILE)
                            c = conn.cursor()
                            c.execute("SELECT qty, quote_qty FROM trades WHERE order_id = ?", (str(oid),))
                            row = c.fetchone()
                            conn.close()
                            
                            old_qty = row[0] if row else 0.0
                            old_quote = row[1] if row else 0.0
                            
                            total_qty = old_qty + group_qty
                            total_quote_qty = old_quote + group_quote
                            avg_price = total_quote_qty / total_qty if total_qty > 0 else 0
                            
                            has_new_trade = True
                            save_trade_to_db(oid, symbol, action, avg_price, total_qty, total_quote_qty, 0.0, trade_time_ms=int(sample_trade['time']))
                
                if has_new_trade:
                    fix_profits()

                last_trade_times[symbol] = max_time_in_this_check
                time.sleep(0.5)
        except Exception as e:
            print(f"Lỗi: {e}")
        time.sleep(10)

@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    data = get_matched_trades_for_web(page=page, per_page=100)
    
    btc_price = 0.0
    try:
        resp = requests.get(f"{BASE_URL}/api/v3/ticker/price?symbol=BTCUSDT", timeout=5)
        if resp.status_code == 200:
            btc_price = float(resp.json().get('price', 0))
    except:
        pass
        
    balances = get_account_balances()
    bal_data = {'USDT': {'free': 0.0, 'locked': 0.0, 'total_usdt': 0.0}, 'BTC': {'free': 0.0, 'locked': 0.0, 'total_usdt': 0.0}}
    if balances:
        for b in balances:
            asset = b['asset']
            if asset in bal_data:
                f = float(b.get('free', 0))
                l = float(b.get('locked', 0))
                bal_data[asset]['free'] = f
                bal_data[asset]['locked'] = l
                if asset == 'USDT':
                    bal_data[asset]['total_usdt'] = f + l
                elif asset == 'BTC':
                    bal_data[asset]['total_usdt'] = (f + l) * btc_price
    
    expected_total = bal_data['USDT']['free'] + bal_data['USDT']['locked'] + (bal_data['BTC']['free'] * btc_price) + data['stats'].get('expected_sells_usdt', 0.0)
                
    return render_template('index.html', trades=data['trades'], stats=data['stats'], symbols=SYMBOLS, balances=bal_data, expected_total=expected_total, btc_price=btc_price, pagination=data['pagination'])

@app.route('/api/setup-auto-sell', methods=['POST'])
def api_setup_auto_sell():
    data = request.json
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute('''INSERT OR REPLACE INTO auto_sell_configs (buy_order_id, symbol, sell_price, split_count, price_step) 
                     VALUES (?, ?, ?, ?, ?)''', 
                  (str(data['order_id']), data['symbol'], float(data['sell_price']), int(data['split_count']), float(data['price_step'])))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Đã cài đặt hẹn bán tự động!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/cancel-auto-sell', methods=['POST'])
def api_cancel_auto_sell():
    data = request.json
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("DELETE FROM auto_sell_configs WHERE buy_order_id = ?", (str(data['order_id']),))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Đã hủy cấu hình hẹn bán!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/daily-profit')
def daily_profit():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT timestamp, profit FROM trades WHERE action = 'SELL' ORDER BY timestamp DESC")
    sells = c.fetchall()
    conn.close()

    daily_stats = {}
    for row in sells:
        date_str = row['timestamp'][:10] 
        if date_str not in daily_stats: daily_stats[date_str] = 0.0
        daily_stats[date_str] += row['profit']

    result = []
    today = datetime.now(TZ_UTC7).date()
    for i in range(30):
        d = today - timedelta(days=i)
        d_str = d.strftime('%Y-%m-%d')
        result.append({'date': d.strftime('%d/%m/%Y'), 'profit': daily_stats.get(d_str, 0.0)})
    return jsonify(result)

@app.route('/api/btc-price')
def api_btc_price():
    symbol = request.args.get('symbol', 'BTCUSDT')
    try:
        resp = requests.get(f"{BASE_URL}/api/v3/ticker/price?symbol={symbol}", timeout=5)
        if resp.status_code == 200:
            price = float(resp.json().get('price', 0))
            return jsonify({"status": "success", "price": price})
    except:
        pass
    return jsonify({"status": "error", "price": 0})

@app.route('/api/balances', methods=['GET'])
def api_balances():
    balances = get_account_balances()
    bal_map = { b['asset']: float(b['free']) for b in balances if float(b['free']) > 0 }
    return jsonify({"status": "success", "balances": bal_map})

@app.route('/api/cancel-order', methods=['POST'])
def api_cancel_order():
    data = request.json
    order_id = data.get('order_id')
    symbol = data.get('symbol')
    if not order_id or not symbol: return jsonify({"status": "error", "message": "Thiếu dữ liệu"}), 400

    cancel_res = cancel_mexc_order(symbol, order_id)
    if cancel_res and 'orderId' in cancel_res:
        return jsonify({"status": "success", "message": "Đã hủy lệnh thành công!"})
    else:
        return jsonify({"status": "error", "message": f"Không thể hủy lệnh"}), 400

@app.route('/api/clear-order', methods=['POST'])
def api_clear_order():
    data = request.json
    order_id = data.get('order_id')
    if not order_id: 
        return jsonify({"status": "error", "message": "Thiếu ID lệnh"}), 400
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO cleared_orders (order_id) VALUES (?)", (str(order_id),))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Đã đánh dấu bán hết thành công!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/edit-order', methods=['POST'])
def edit_order():
    data = request.json
    order_id = str(data.get('order_id'))
    symbol = data.get('symbol')
    side = data.get('side')
    old_usdt = float(data.get('usdt_val'))
    new_price = float(data.get('new_price'))
    old_qty = float(data.get('qty'))

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT buy_order_id FROM order_links WHERE sell_order_id=?", (order_id,))
    link_row = c.fetchone()
    buy_order_id = link_row[0] if link_row else None
    conn.close()

    cancel_res = cancel_mexc_order(symbol, order_id)
    if not cancel_res or 'orderId' not in cancel_res: return jsonify({"status": "error", "message": "Lỗi hủy lệnh cũ"}), 400
        
    time.sleep(1)
    new_qty = (old_usdt / new_price) if side == 'BUY' else old_qty
    
    create_res = create_mexc_order(symbol, side, new_qty, new_price)
    if create_res and 'orderId' in create_res:
        new_order_id = str(create_res['orderId'])
        if buy_order_id:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO order_links (sell_order_id, buy_order_id) VALUES (?, ?)", (new_order_id, buy_order_id))
            conn.commit()
            conn.close()
        return jsonify({"status": "success", "message": "Sửa lệnh thành công!"})
    else:
        return jsonify({"status": "error", "message": "Lỗi đặt lệnh mới"}), 500

@app.route('/api/create-order', methods=['POST'])
def api_create_order():
    data = request.json
    symbol = data.get('symbol')
    side = data.get('side')
    price = float(data.get('price'))
    amount = float(data.get('amount'))
    buy_order_id = data.get('buy_order_id')

    qty = (amount / price) if side == 'BUY' else amount
    
    create_res = create_mexc_order(symbol, side, qty, price)
    if create_res and 'orderId' in create_res:
        new_order_id = str(create_res['orderId'])
        if side == 'SELL' and buy_order_id:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO order_links (sell_order_id, buy_order_id) VALUES (?, ?)", (new_order_id, str(buy_order_id)))
            conn.commit()
            conn.close()
        return jsonify({"status": "success", "message": f"Đặt lệnh {side} thành công!"})
    else:
        msg = create_res.get('msg', 'Lỗi') if create_res else 'Timeout'
        return jsonify({"status": "error", "message": msg}), 400

@app.route('/api/create-grid-buy', methods=['POST'])
def api_create_grid_buy():
    data = request.json
    symbol = data.get('symbol', 'BTCUSDT')
    total_usdt = float(data.get('total_usdt', 0))
    order_count = int(data.get('order_count', 1))
    start_price = float(data.get('start_price', 0))
    price_step = float(data.get('price_step', 0))

    if total_usdt <= 0 or order_count <= 0 or start_price <= 0:
        return jsonify({"status": "error", "message": "Dữ liệu không hợp lệ"}), 400

    base_usdt_per_order = math.floor((total_usdt / order_count) * 100) / 100.0
    
    success_count = 0
    error_msgs = []

    for i in range(order_count):
        current_price = start_price - (i * price_step)
        qty = math.floor((base_usdt_per_order / current_price) * 100000000) / 100000000.0
        
        if qty > 0:
            res = create_mexc_order(symbol, 'BUY', qty, current_price)
            if res and 'orderId' in res:
                success_count += 1
            else:
                err = res.get('msg', 'Lỗi không xác định') if res else 'Timeout'
                error_msgs.append(f"Đơn #{i+1}: {err}")
                
        time.sleep(0.1)

    if success_count == order_count:
        return jsonify({"status": "success", "message": f"Đã đặt thành công {success_count}/{order_count} lệnh mua!"})
    elif success_count > 0:
        return jsonify({"status": "error", "message": f"Chỉ đặt được {success_count}/{order_count} lệnh. Lỗi: {', '.join(error_msgs)}"})
    else:
        return jsonify({"status": "error", "message": f"Không thể đặt lệnh. Lỗi: {', '.join(error_msgs)}"}), 500

if __name__ == "__main__":
    init_db()  # <-- Đã thêm gọi init_db() trước khi chạy web để tránh lỗi SQLite table
    bot_thread = threading.Thread(target=bot_loop)
    bot_thread.daemon = True 
    bot_thread.start()
    app.run(host='0.0.0.0', port=WEB_PORT, debug=False)