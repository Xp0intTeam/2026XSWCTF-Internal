import random
import sqlite3
from datetime import datetime
from pathlib import Path

from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "portal.db"

random.seed(20261107)

# username, name, department, phone, email, title, role, sso_enabled
USERS = [
    ("admin", "Test Account", "信息技术部", "13800000001", "admin@js.local", "测试工程师", "user", 1),
    ("ethan.cole", "Ethan Cole", "市场部", "13800000002", "ethan.cole@js.local", "市场经理", "user", 0),
    ("maya.chen", "Maya Chen", "财务部", "13800000003", "maya.chen@js.local", "会计", "user", 0),
    ("liam.bennett", "Liam Bennett", "信息技术部", "13800000004", "liam.bennett@js.local", "运维工程师", "user", 1),
    ("nora.patel", "Nora Patel", "合规部", "13800000005", "nora.patel@js.local", "审计专员", "user", 1),
    ("owen.brooks", "Owen Brooks", "人力资源部", "13800000006", "owen.brooks@js.local", "HRBP", "user", 0),
    ("ava.sinclair", "Ava Sinclair", "研发中心", "13800000007", "ava.sinclair@js.local", "后端工程师", "user", 0),
    ("noah.grant", "Noah Grant", "设计部", "13800000008", "noah.grant@js.local", "UI 设计师", "user", 0),
    ("chloe.rivera", "Chloe Rivera", "销售部", "13800000009", "chloe.rivera@js.local", "销售经理", "user", 0),
    ("lucas.hayes", "Lucas Hayes", "研发中心", "13800000010", "lucas.hayes@js.local", "前端工程师", "user", 0),
    ("isla.morgan", "Isla Morgan", "法务部", "13800000011", "isla.morgan@js.local", "法务专员", "user", 0),
    ("leo.fischer", "Leo Fischer", "研发中心", "13800000012", "leo.fischer@js.local", "测试工程师", "user", 0),
    ("ruby.sanders", "Ruby Sanders", "行政部", "13800000013", "ruby.sanders@js.local", "行政主管", "user", 0),
    ("adam.whitfield", "Adam Whitfield", "财务部", "13800000014", "adam.whitfield@js.local", "财务经理", "user", 0),
    ("elena.rossi", "Elena Rossi", "研发中心", "13800000015", "elena.rossi@js.local", "算法工程师", "user", 0),
    ("marcus.reed", "Marcus Reed", "研发中心", "13800000016", "marcus.reed@js.local", "高级工程师", "admin", 1),
    ("sophie.turner", "Sophie Turner", "市场部", "13800000017", "sophie.turner@js.local", "品牌专员", "user", 0),
    ("daniel.kim", "Daniel Kim", "销售部", "13800000018", "daniel.kim@js.local", "客户经理", "user", 0),
    ("grace.walker", "Grace Walker", "人力资源部", "13800000019", "grace.walker@js.local", "招聘专员", "user", 0),
    ("henry.adams", "Henry Adams", "研发中心", "13800000020", "henry.adams@js.local", "运维开发", "user", 0),
    ("lily.zhang", "Lily Zhang", "设计部", "13800000021", "lily.zhang@js.local", "交互设计师", "user", 0),
    ("jack.foster", "Jack Foster", "销售部", "13800000022", "jack.foster@js.local", "渠道经理", "user", 0),
    ("zoe.hart", "Zoe Hart", "合规部", "13800000023", "zoe.hart@js.local", "合规经理", "user", 0),
    ("ryan.cooper", "Ryan Cooper", "行政部", "13800000024", "ryan.cooper@js.local", "前台", "user", 0),
    ("mia.hughes", "Mia Hughes", "研发中心", "13800000025", "mia.hughes@js.local", "架构师", "user", 0),
    ("oliver.stone", "Oliver Stone", "财务部", "13800000026", "oliver.stone@js.local", "出纳", "user", 0),
    ("emily.carter", "Emily Carter", "市场部", "13800000027", "emily.carter@js.local", "活动策划", "user", 0),
    ("nathan.price", "Nathan Price", "设计部", "13800000028", "nathan.price@js.local", "视觉设计师", "user", 0),
    ("hannah.lee", "Hannah Lee", "销售部", "13800000029", "hannah.lee@js.local", "销售代表", "user", 0),
    ("samuel.wright", "Samuel Wright", "信息技术部", "13800000030", "samuel.wright@js.local", "网络工程师", "user", 0),
]


def random_password(length=20):
    alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%"
    return "".join(random.choice(alphabet) for _ in range(length))


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL,
            title TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            sso_enabled INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for username, name, department, phone, email, title, role, sso_enabled in USERS:
        conn.execute(
            """
            INSERT INTO users
                (username, name, department, phone, email, title,
                 password_hash, role, sso_enabled, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                name,
                department,
                phone,
                email,
                title,
                generate_password_hash(random_password()),
                role,
                sso_enabled,
                created_at,
            ),
        )

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    print(f"seeded {total} users -> {DB_PATH}")


if __name__ == "__main__":
    main()
