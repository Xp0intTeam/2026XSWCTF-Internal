"""Local CTF development server. Intentionally vulnerable directory and ledger routes."""
from flask import Flask, request, jsonify, session, send_from_directory
from pathlib import Path
from threading import RLock
import json, os, secrets, sqlite3, uuid, random

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('PAWN_DATA_DIR', str(ROOT / '.runtime')))
DATA.mkdir(parents=True, exist_ok=True)
keyfile = DATA / 'session.key'
if not keyfile.exists():
    keyfile.write_bytes(secrets.token_bytes(32))
app = Flask(__name__, static_folder=str(ROOT / 'assets'), static_url_path='/assets')
app.secret_key = keyfile.read_bytes()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=16*1024)
lock = RLock()
CATALOG = {
    'fruit': {'name':'营养果','category':'食品','asset':'nutrifruit.png','description':'水培农户种植的营养果，下层区常见食物。','reference':6},
    'noodle': {'name':'杯面','category':'食品','asset':'cup_noodle.png','description':'未拆封的便携杯面。','reference':8},
    'snack': {'name':'能量棒','category':'食品','asset':'li_eat_snackbar.png','description':'独立包装的空间站零食。','reference':5},
    'soap': {'name':'肥皂','category':'日用品','asset':'soap.png','description':'包装完整的清洁肥皂。','reference':6},
    'paper': {'name':'卫生纸','category':'日用品','asset':'toilet_paper.png','description':'空间站配给的日用纸。','reference':5},
    'paste': {'name':'牙膏','category':'日用品','asset':'toothpaste.png','description':'一管未开封的牙膏。','reference':8},
    'bandage': {'name':'止血绷带','category':'药品','asset':'hemostatic_bandage_small.png','description':'密封完好的医用止血绷带。','reference':10},
    'dressing': {'name':'外用敷料','category':'药品','asset':'topical_bandage_small.png','description':'药品商带来的独立包装敷料。','reference':8},
    'injector': {'name':'粉色注射剂','category':'药品','asset':'injector_pink.png','description':'来自上层区药品商的游戏内医疗补给。','reference':12},
}
GROUPS = {'food':['fruit','noodle','snack'],'household':['soap','paper','paste'],
          'medicine':['bandage','dressing','injector']}
BUY_PRICES = {k:max(1,v['reference']//2) for k,v in CATALOG.items()}

def make_visit(kind, rng):
    group=kind.removesuffix('_buyer')
    if kind.endswith('_buyer'):
        name,source={'food':('饥饿的太空居民','CreateHungrySpacer'),
                     'household':('下层区住户','CreateSpacerHousehold'),
                     'medicine':('受伤的太空居民','CreateInjuredSpacer')}[group]
        return {'source':source,'name':name,'portrait':'person1.png','mode':'sell','stock':[],
                'accepts':GROUPS[group],'budget':22}
    name,source={'food':('食品贩子','food-pool-adaptation'),
                 'household':('日用品贩子','household-pool-adaptation'),
                 'medicine':('上层区药品商','CreateShadyPharmacist')}[group]
    if group=='medicine':
        stock=['bandage','dressing','dressing','injector','injector']
    else:
        stock=GROUPS[group]+[rng.choice(GROUPS[group]) for _ in range(rng.randint(1,2))]
    return {'source':source,'name':name,'portrait':rng.choice(['person0.png','person2.png']),
            'mode':'buy','stock':stock,'accepts':[],'budget':0}

def make_days():
    rng=random.Random(secrets.randbits(64))
    days=[]
    for _ in range(3):
        groups=['food','household','medicine']
        buyer_groups=[rng.choice(groups) for _ in range(3)]
        other_suppliers=[g for g in buyer_groups if g!='medicine'] or ['food','household']
        suppliers=['medicine', rng.choice(other_suppliers)]
        first_supplier=rng.choice(suppliers)
        remaining=[*suppliers, *(g+'_buyer' for g in buyer_groups)]
        remaining.remove(first_supplier)
        rng.shuffle(remaining)
        kinds=[first_supplier]+remaining
        days.append([make_visit(k,rng) for k in kinds])
    return days

def visit(g):
    return g['days'][g['day']-1][g['customer']] if g['customer']<5 else None

# offers = frontInvinvElement (customer goods); staged = backInvinvElement (weighing table).
def enter_visit(g):
    v=visit(g)
    g['offers']=[unit(k) for k in v['stock']] if v else []
    g['incoming']=g['offers'][0] if g['offers'] else None
    g['budget']=v['budget'] if v else 0
    g['staged']=[]

def unit(sku, x=0, y=0):
    return {'id': str(uuid.uuid4()), 'sku': sku, 'x': x, 'y': y}

def new_game():
    g={'schema':7,'version':0,'day':1,'customer':0,'money':40,'profit':0,
       'own_id':str(uuid.uuid4()),'inventory':[unit('bandage'),unit('fruit',2)],
       'staged':[],'message':'卷帘门打开了，今天的第一位客人来了。','logs':[],
       'failed':False,'won':False,'deal':False,'special':False,'days':make_days()}
    enter_visit(g)
    return g

def folder():
    if 'player' not in session:
        session['player'] = secrets.token_hex(24)
    p = DATA / session['player']
    p.mkdir(exist_ok=True)
    if not (p / 'state.json').exists() or json.loads((p / 'state.json').read_text(encoding='utf-8')).get('schema') != 7:
        initialize(p)
    return p

def initialize(p):
    g = new_game()
    meta = {'target_id': str(uuid.uuid4()), 'phone': '07' + ''.join(str(secrets.randbelow(10)) for _ in range(10)),
            'code': secrets.token_hex(5)}
    (p / 'meta.json').write_text(json.dumps(meta), encoding='utf-8')
    db = sqlite3.connect(p / 'directory.db')
    db.execute('DROP TABLE IF EXISTS merchants')
    db.execute('DROP TABLE IF EXISTS private_merchants')
    db.execute('CREATE TABLE merchants(shop_id TEXT, name TEXT, category TEXT, daily_turnover INTEGER, is_public INTEGER)')
    db.executemany('INSERT INTO merchants VALUES(?,?,?,?,?)', [
        (g['own_id'], '第17号当铺', '旧货收售', 36, 1),
        (str(uuid.uuid4()), '轨道杂货', '日用补给', 42, 1),
        (str(uuid.uuid4()), '旧港药房', '药品补给', 48, 1)])
    db.execute('CREATE TABLE private_merchants(shop_id TEXT, name TEXT, category TEXT, daily_turnover INTEGER)')
    db.execute('INSERT INTO private_merchants VALUES(?,?,?,?)',
               (meta['target_id'], '灰隼商行', '未挂牌商户', 1840))
    db.commit(); db.close()
    write(p, g)

def read(p):
    g = json.loads((p / 'state.json').read_text(encoding='utf-8'))
    if g.get('staged') is None:
        g['staged'] = []
    elif isinstance(g['staged'], dict):
        g['staged'] = [g['staged']]
    return g

def write(p, g):
    tmp = p / 'state.tmp'
    tmp.write_text(json.dumps(g, ensure_ascii=False), encoding='utf-8')
    tmp.replace(p / 'state.json')

def customer(g):
    if g['special']:
        return {'name':'王哥','portrait':'person5.png','mode':'sell','sku':'bandage','price':400,'accepts':['bandage'],'budget':400}
    v=visit(g)
    if not v:
        return None
    if g['staged']:
        current = g['staged'][-1]
        u=next((u for u in g['offers']+g['inventory'] if u['id']==current['unit_id']),None)
        sku=u['sku'] if u else None
    else:
        sku=g['offers'][0]['sku'] if g['offers'] else (v['accepts'][0] if v['accepts'] else None)
    price=(BUY_PRICES[sku] if v['mode']=='buy' else CATALOG[sku]['reference']) if sku else 0
    return {'name':v['name'],'portrait':v['portrait'],'mode':v['mode'],'sku':sku,'price':price,
            'accepts':v['accepts'],'budget':g['budget']}

def public(g):
    # Never expose target IDs, the phone, the password, or price acceptance limits here.
    r = {k:v for k,v in g.items() if k not in ('days',)}
    r['current'] = customer(g)
    r['catalog'] = CATALOG
    if g['won']:
        r['flag'] = os.environ.get('GZCTF_FLAG') or os.environ.get('GZ_FLAG') or 'flag{development_sql_and_object_authorization}'
    return r

def err(message, status=400):
    return jsonify(error=message), status

def next_customer(g):
    g['customer']+=1
    enter_visit(g)

def integer(v):
    return type(v) is int

def valid_slot(g, x, y, exclude=None):
    if not integer(x) or not integer(y) or not (0 <= x <= 22 and 0 <= y <= 7):
        return False
    if any(u['id'] != exclude and x < u['x']+2 and x+2 > u['x'] and y < u['y']+3 and y+3 > u['y'] for u in g['inventory']):
        return False
    return not any(s['kind'] == 'buy' and s['unit_id'] != exclude and x < s['x']+2 and x+2 > s['x'] and y < s['y']+3 and y+3 > s['y'] for s in g.get('staged', []))

def log(g, message):
    g['message'] = message
    g['logs'] = ([message] + g['logs'])[:30]

@app.get('/')
def index():
    return send_from_directory(ROOT, 'index.html')

@app.get('/app.js')
def script():
    return send_from_directory(ROOT, 'app.js')

@app.get('/style.css')
def style():
    return send_from_directory(ROOT, 'style.css')

@app.get('/api/state')
def state():
    with lock:
        return jsonify(public(read(folder())))

@app.get('/api/merchants')
def merchants():
    with lock:
        p = folder()
        q = request.args.get('q', '')
        if len(q) > 1200:
            return err('查询过长')
        db = sqlite3.connect(p / 'directory.db')
        db.row_factory = sqlite3.Row
        # Deliberate SQL injection. This DB contains only the merchant directory.
        sql = "SELECT shop_id,name,category,daily_turnover FROM merchants WHERE name LIKE '%" + q + "%' AND is_public=1"
        try:
            rows = [dict(row) for row in db.execute(sql).fetchmany(30)]
            return jsonify(records=rows)
        except sqlite3.Error as e:
            return err('商会查询异常：' + str(e))
        finally:
            db.close()

@app.get('/api/shops/<shop_id>/ledger')
def ledger(shop_id):
    with lock:
        p = folder(); g = read(p)
        meta = json.loads((p / 'meta.json').read_text(encoding='utf-8'))
        # Deliberate horizontal authorization flaw: logged-in shop owner only,
        # missing the check that shop_id equals g['own_id'].
        if shop_id == g['own_id']:
            return jsonify(shop='第17号当铺', income=g['profit'], balance=g['money'], entries=g['logs'])
        if shop_id == meta['target_id']:
            return jsonify(shop='灰隼商行', income=1840, entries=['常规零售：40', '特殊收购：1800'],
                           contact='王哥', phone=meta['phone'], code=meta['code'],
                           memo='止血绷带一卷，试单价400信用点。报口令，只接一次。')
        return err('未找到经营档案', 404)

@app.post('/api/action/<action>')
def action(action):
    with lock:
        p = folder(); g = read(p); data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return err('请求格式错误')
        if data.get('version') != g['version']:
            return err('柜台状态已更新，请重试', 409)
        if action == 'restart':
            initialize(p)
            return jsonify(public(read(p)))
        if g['won'] or g['failed']:
            return err('本次营业已经结束')
        c = customer(g)
        if action == 'stage':
            if not c:
                return err('当前没有顾客')
            if len(g['staged']) >= 3:
                return err('称重台最多放三件货，先成交或撤回。')
            if any(s['unit_id'] == data.get('unit_id') for s in g['staged']):
                return err('这件货物已经在称重台上。')
            if g['special'] and g['staged']:
                return err('王哥这单只收一卷绷带。')
            if c['mode'] == 'buy':
                if not any(u['id']==data.get('unit_id') for u in g['offers']):
                    return err('不是这位顾客的货物')
                x, y = data.get('x'), data.get('y')
                if not valid_slot(g, x, y):
                    return err('库存位置被占用或放不下')
                g['staged'].append({'kind': 'buy', 'unit_id': data['unit_id'], 'x': x, 'y': y})
            else:
                u = next((u for u in g['inventory'] if u['id'] == data.get('unit_id')), None)
                if not u or u['sku'] not in c['accepts']:
                    return err('这不是顾客需要的货物')
                if CATALOG[u['sku']]['reference'] > g['budget'] and not g['special']:
                    return err('顾客剩余预算不足')
                g['staged'].append({'kind': 'sell', 'unit_id': u['id']})
            log(g, '货物已放上交易称重台，核对报价后按绿色箭头成交。')
        elif action == 'unstage':
            uid = data.get('unit_id')
            if uid:
                g['staged'] = [s for s in g['staged'] if s['unit_id'] != uid]
            else:
                g['staged'] = []
            log(g, '已撤回货物，尚未结算。')
        elif action == 'move':
            u = next((u for u in g['inventory'] if u['id'] == data.get('unit_id')), None)
            if not u or any(s['unit_id'] == u['id'] for s in g['staged']):
                return err('不能移动这件货物')
            if not valid_slot(g, data.get('x'), data.get('y'), u['id']):
                return err('库存位置被占用或放不下')
            u['x'], u['y'] = data['x'], data['y']
        elif action == 'confirm':
            if not c or not g['staged']:
                return err('先拖入货物，再确认成交')
            kinds = {s['kind'] for s in g['staged']}
            if len(kinds) != 1:
                return err('称重台上不能混放收购和售出货物')
            if 'buy' in kinds:
                items = []
                for s in g['staged']:
                    u = next((u for u in g['offers'] if u['id'] == s['unit_id']), None)
                    if not u:
                        return err('货物状态已变化')
                    if not valid_slot(g, s['x'], s['y'], u['id']):
                        return err('库存位置被占用或放不下')
                    items.append((s, u))
                total = sum(BUY_PRICES[u['sku']] for s, u in items)
                if g['money'] < total:
                    return err('现金不足，不能收购')
                for s, u in items:
                    u['x'] = s['x']; u['y'] = s['y']
                    g['offers'].remove(u); g['inventory'].append(u)
                g['money'] -= total; g['profit'] -= total
                g['incoming'] = g['offers'][0] if g['offers'] else None
                message = '收购' + '、'.join(CATALOG[u['sku']]['name'] for s, u in items) + ' −' + str(total) + '¢'
            else:
                items = []
                total = 0
                for s in g['staged']:
                    u = next((u for u in g['inventory'] if u['id'] == s['unit_id']), None)
                    if not u or u['sku'] not in c['accepts']:
                        return err('货物状态已变化')
                    price = 400 if g['special'] else CATALOG[u['sku']]['reference']
                    total += price
                    items.append((s, u, price))
                if not g['special'] and g['budget'] < total:
                    return err('顾客剩余预算不足')
                for s, u, price in items:
                    g['inventory'].remove(u); g['money'] += price; g['profit'] += price
                if not g['special']:
                    g['budget'] -= total
                message = '售出' + '、'.join(CATALOG[u['sku']]['name'] for s, u, price in items) + ' +' + str(total) + '¢'
            g['staged'] = []
            if g['special']:
                g['special'] = False; g['deal'] = True
            elif (c['mode'] == 'buy' and not g['offers']) or (c['mode'] == 'sell' and g['budget'] == 0):
                next_customer(g)
            log(g, message)
        elif action == 'skip':
            if g['special']:
                g['special'] = False; g['staged'] = []
            elif c:
                next_customer(g)
            log(g, '送走了顾客，未发生交易。')
        elif action == 'end_day':
            g['staged'] = []; g['special'] = False
            if g['day'] == 3:
                if g['money'] >= 300:
                    g['money'] -= 300; g['won'] = True; log(g, '房租已付清，租约续期。')
                else:
                    g['failed'] = True; log(g, '房租不足，房东收回了钥匙。')
            else:
                g['day'] += 1; g['customer'] = 0; g['profit'] = 0
                enter_visit(g); log(g, '新的一天开始了。')
        elif action == 'phone':
            meta = json.loads((p / 'meta.json').read_text(encoding='utf-8'))
            number = ''.join(ch for ch in str(data.get('number', '')) if ch.isdigit())
            if number != meta['phone']:
                return err('线路忙音，没有人接听。')
            if data.get('code') != meta['code']:
                return err('“谁介绍你来的？没有口令不谈生意。”')
            if g['deal']:
                return err('“这单已经结清，下次再聊。”')
            g['staged'] = []; g['special'] = True
            log(g, '王哥已到柜台，收购一卷止血绷带，报价400信用点。')
        elif action == 'rent':
            if g['money'] < 300:
                return err('还差' + str(300-g['money']) + '信用点房租')
            g['money'] -= 300; g['won'] = True; g['staged'] = []
            log(g, '支付房租 −300¢，店铺保住了。')
        else:
            return err('未知操作', 404)
        g['version'] += 1
        write(p, g)
        return jsonify(public(g))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '8766')), debug=False, threaded=True)
