"""Flask admin dashboard for the referral bot."""

import logging
import sqlite3
from pathlib import Path

import requests
from flask import Flask, flash, redirect, render_template_string, request, url_for

from config import (
    BOT_TOKEN,
    DASHBOARD_HOST,
    DASHBOARD_PORT,
    DASHBOARD_SECRET_KEY,
    DATABASE_PATH,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = DASHBOARD_SECRET_KEY

BASE_DIR = Path(__file__).resolve().parent


def get_db_connection():
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_statistics() -> dict:
    """Fetch bot statistics from database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_users,
            SUM(CASE WHEN is_registered = 1 THEN 1 ELSE 0 END) AS registered_users,
            COALESCE(SUM(points), 0) AS total_points
        FROM users
        """
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else {"total_users": 0, "registered_users": 0, "total_points": 0}


def get_all_users():
    """Fetch all users sorted by points."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users ORDER BY points DESC, created_at ASC"
    )
    users = cursor.fetchall()
    conn.close()
    return users


def get_top_users(limit: int = 10):
    """Fetch top users by points with invited count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT u.*,
            (SELECT COUNT(*) FROM users i WHERE i.invited_by = u.telegram_id) AS invited_count
        FROM users u
        ORDER BY u.points DESC, u.created_at ASC
        LIMIT ?
        """,
        (limit,),
    )
    users = cursor.fetchall()
    conn.close()
    return users


def broadcast_message(text: str) -> tuple[int, int]:
    """Send broadcast message to all users via Telegram Bot API."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT telegram_id FROM users")
    user_ids = [row[0] for row in cursor.fetchall()]
    conn.close()

    delivered = 0
    failed = 0
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    for user_id in user_ids:
        try:
            response = requests.post(
                api_url,
                json={"chat_id": user_id, "text": text, "parse_mode": "HTML"},
                timeout=10,
            )
            if response.status_code == 200:
                delivered += 1
            else:
                failed += 1
                logger.warning("Failed to send to %s: %s", user_id, response.text)
        except Exception as exc:
            failed += 1
            logger.error("Error sending to %s: %s", user_id, exc)

    return delivered, failed


# ── Base template with Bootstrap 5 ──────────────────────────────────────────

BASE_TEMPLATE = """
<!DOCTYPE html>
<html lang="uz">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}ISA Konkurs Admin{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet">
    <style>
        :root {
            --sidebar-width: 240px;
            --primary: #4f46e5;
            --primary-dark: #4338ca;
        }
        body {
            background-color: #f8fafc;
            font-family: 'Segoe UI', system-ui, sans-serif;
        }
        .sidebar {
            width: var(--sidebar-width);
            min-height: 100vh;
            background: linear-gradient(180deg, #1e1b4b 0%, #312e81 100%);
            position: fixed;
            top: 0;
            left: 0;
            padding-top: 1rem;
        }
        .sidebar .nav-link {
            color: rgba(255,255,255,0.75);
            padding: 0.75rem 1.5rem;
            border-radius: 0.5rem;
            margin: 0.15rem 0.75rem;
            transition: all 0.2s;
        }
        .sidebar .nav-link:hover,
        .sidebar .nav-link.active {
            color: #fff;
            background: rgba(255,255,255,0.15);
        }
        .sidebar .nav-link i { margin-right: 0.5rem; }
        .sidebar-brand {
            color: #fff;
            font-size: 1.25rem;
            font-weight: 700;
            padding: 1rem 1.5rem 1.5rem;
            border-bottom: 1px solid rgba(255,255,255,0.1);
            margin-bottom: 0.5rem;
        }
        .main-content {
            margin-left: var(--sidebar-width);
            padding: 2rem;
        }
        .stat-card {
            border: none;
            border-radius: 1rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
            transition: transform 0.2s;
        }
        .stat-card:hover { transform: translateY(-2px); }
        .stat-icon {
            width: 48px;
            height: 48px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
        }
        .table-card {
            border: none;
            border-radius: 1rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }
        .badge-rank-1 { background: #fbbf24; color: #78350f; }
        .badge-rank-2 { background: #d1d5db; color: #374151; }
        .badge-rank-3 { background: #f97316; color: #fff; }
    </style>
</head>
<body>
    <nav class="sidebar">
        <div class="sidebar-brand">
            <i class="bi bi-robot"></i> ISA Konkurs
        </div>
        <ul class="nav flex-column">
            <li class="nav-item">
                <a class="nav-link {% if active == 'home' %}active{% endif %}" href="{{ url_for('home') }}">
                    <i class="bi bi-house"></i> Bosh sahifa
                </a>
            </li>
            <li class="nav-item">
                <a class="nav-link {% if active == 'users' %}active{% endif %}" href="{{ url_for('users') }}">
                    <i class="bi bi-people"></i> Foydalanuvchilar
                </a>
            </li>
            <li class="nav-item">
                <a class="nav-link {% if active == 'top' %}active{% endif %}" href="{{ url_for('top_users') }}">
                    <i class="bi bi-trophy"></i> Top foydalanuvchilar
                </a>
            </li>
            <li class="nav-item">
                <a class="nav-link {% if active == 'broadcast' %}active{% endif %}" href="{{ url_for('broadcast') }}">
                    <i class="bi bi-megaphone"></i> Xabar yuborish
                </a>
            </li>
        </ul>
    </nav>

    <main class="main-content">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }} alert-dismissible fade show" role="alert">
                        {{ message }}
                        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        {% block content %}{% endblock %}
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""


@app.route("/")
def home():
    """Dashboard home page with statistics."""
    stats = get_statistics()
    top_users = get_top_users(5)
    return render_template_string(
        BASE_TEMPLATE + """
        {% block title %}Bosh sahifa — ISA Konkurs Admin{% endblock %}
        {% block content %}
        <h2 class="mb-4">Bosh sahifa</h2>
        <div class="row g-4 mb-4">
            <div class="col-md-4">
                <div class="card stat-card p-3">
                    <div class="d-flex align-items-center">
                        <div class="stat-icon bg-primary bg-opacity-10 text-primary me-3">
                            <i class="bi bi-people-fill"></i>
                        </div>
                        <div>
                            <div class="text-muted small">Jami foydalanuvchilar</div>
                            <div class="fs-3 fw-bold">{{ stats.total_users }}</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="card stat-card p-3">
                    <div class="d-flex align-items-center">
                        <div class="stat-icon bg-success bg-opacity-10 text-success me-3">
                            <i class="bi bi-person-check-fill"></i>
                        </div>
                        <div>
                            <div class="text-muted small">Ro'yxatdan o'tganlar</div>
                            <div class="fs-3 fw-bold">{{ stats.registered_users }}</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="card stat-card p-3">
                    <div class="d-flex align-items-center">
                        <div class="stat-icon bg-warning bg-opacity-10 text-warning me-3">
                            <i class="bi bi-star-fill"></i>
                        </div>
                        <div>
                            <div class="text-muted small">Jami ballar</div>
                            <div class="fs-3 fw-bold">{{ stats.total_points }}</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="card table-card">
            <div class="card-header bg-white border-0 pt-3">
                <h5 class="mb-0"><i class="bi bi-trophy text-warning"></i> Top 5 foydalanuvchilar</h5>
            </div>
            <div class="card-body p-0">
                <table class="table table-hover mb-0">
                    <thead class="table-light">
                        <tr>
                            <th>#</th>
                            <th>Ism</th>
                            <th>Ball</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for user in top_users %}
                        <tr>
                            <td>
                                {% if loop.index == 1 %}🥇
                                {% elif loop.index == 2 %}🥈
                                {% elif loop.index == 3 %}🥉
                                {% else %}{{ loop.index }}{% endif %}
                            </td>
                            <td>{{ user['full_name'] or user['username'] or '—' }}</td>
                            <td><span class="badge bg-primary">{{ user['points'] }}</span></td>
                        </tr>
                        {% else %}
                        <tr><td colspan="3" class="text-center text-muted py-4">Foydalanuvchilar yo'q</td></tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        {% endblock %}
        """,
        stats=stats,
        top_users=top_users,
        active="home",
    )


@app.route("/users")
def users():
    """Users list page."""
    all_users = get_all_users()
    return render_template_string(
        BASE_TEMPLATE + """
        {% block title %}Foydalanuvchilar — ISA Konkurs Admin{% endblock %}
        {% block content %}
        <h2 class="mb-4">Foydalanuvchilar <span class="badge bg-secondary">{{ users|length }}</span></h2>
        <div class="card table-card">
            <div class="card-body p-0">
                <div class="table-responsive">
                    <table class="table table-hover mb-0">
                        <thead class="table-light">
                            <tr>
                                <th>ID</th>
                                <th>Ism</th>
                                <th>Username</th>
                                <th>Telefon</th>
                                <th>Ball</th>
                                <th>Referal kodi</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for user in users %}
                            <tr>
                                <td><code>{{ user['telegram_id'] }}</code></td>
                                <td>{{ user['full_name'] or '—' }}</td>
                                <td>{% if user['username'] %}@{{ user['username'] }}{% else %}—{% endif %}</td>
                                <td>{{ user['phone_number'] or '—' }}</td>
                                <td><span class="badge bg-primary">{{ user['points'] }}</span></td>
                                <td><code>{{ user['referral_code'] or '—' }}</code></td>
                            </tr>
                            {% else %}
                            <tr><td colspan="6" class="text-center text-muted py-4">Foydalanuvchilar yo'q</td></tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
        {% endblock %}
        """,
        users=all_users,
        active="users",
    )


@app.route("/top")
def top_users():
    """Top users ranking page."""
    top = get_top_users(10)
    return render_template_string(
        BASE_TEMPLATE + """
        {% block title %}Top foydalanuvchilar — ISA Konkurs Admin{% endblock %}
        {% block content %}
        <h2 class="mb-4"><i class="bi bi-trophy text-warning"></i> Top 10 foydalanuvchilar</h2>
        <div class="card table-card">
            <div class="card-body p-0">
                <table class="table table-hover mb-0">
                    <thead class="table-light">
                        <tr>
                            <th>O'rin</th>
                            <th>Ism</th>
                            <th>Username</th>
                            <th>Ball</th>
                            <th>Takliflar</th>
                        </tr>
                    </thead>
                    <tbody>
                        {% for user in users %}
                        <tr>
                            <td>
                                {% if loop.index == 1 %}
                                    <span class="badge badge-rank-1">🥇 1</span>
                                {% elif loop.index == 2 %}
                                    <span class="badge badge-rank-2">🥈 2</span>
                                {% elif loop.index == 3 %}
                                    <span class="badge badge-rank-3">🥉 3</span>
                                {% else %}
                                    {{ loop.index }}
                                {% endif %}
                            </td>
                            <td>{{ user['full_name'] or '—' }}</td>
                            <td>{% if user['username'] %}@{{ user['username'] }}{% else %}—{% endif %}</td>
                            <td><span class="badge bg-primary fs-6">{{ user['points'] }}</span></td>
                            <td>{{ user['invited_count'] }}</td>
                        </tr>
                        {% else %}
                        <tr><td colspan="5" class="text-center text-muted py-4">Foydalanuvchilar yo'q</td></tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
        {% endblock %}
        """,
        users=top,
        active="top",
    )


@app.route("/broadcast", methods=["GET", "POST"])
def broadcast():
    """Broadcast message page."""
    result = None
    if request.method == "POST":
        message_text = request.form.get("message", "").strip()
        if not message_text:
            flash("Xabar matni bo'sh bo'lmasligi kerak.", "danger")
        else:
            delivered, failed = broadcast_message(message_text)
            result = {"delivered": delivered, "failed": failed}
            flash(f"Xabar yuborildi! Yetkazildi: {delivered}, Xato: {failed}", "success")

    return render_template_string(
        BASE_TEMPLATE + """
        {% block title %}Xabar yuborish — ISA Konkurs Admin{% endblock %}
        {% block content %}
        <h2 class="mb-4"><i class="bi bi-megaphone"></i> Xabar yuborish</h2>
        <div class="row">
            <div class="col-lg-8">
                <div class="card table-card p-4">
                    <form method="POST">
                        <div class="mb-3">
                            <label for="message" class="form-label fw-semibold">Xabar matni</label>
                            <textarea class="form-control" id="message" name="message" rows="6"
                                placeholder="Barcha foydalanuvchilarga yuboriladigan xabarni yozing..." required></textarea>
                            <div class="form-text">HTML format qo'llab-quvvatlanadi.</div>
                        </div>
                        <button type="submit" class="btn btn-primary px-4"
                            onclick="return confirm('Barcha foydalanuvchilarga xabar yuborilsinmi?')">
                            <i class="bi bi-send"></i> Yuborish
                        </button>
                    </form>
                </div>
            </div>
            <div class="col-lg-4">
                <div class="card table-card p-4">
                    <h6 class="text-muted mb-3">Eslatma</h6>
                    <ul class="small text-muted">
                        <li>Xabar barcha ro'yxatdan o'tgan foydalanuvchilarga yuboriladi</li>
                        <li>Bot bloklangan foydalanuvchilarga yuborib bo'lmaydi</li>
                        <li>Natijada yetkazilgan va xato soni ko'rsatiladi</li>
                    </ul>
                </div>
            </div>
        </div>
        {% endblock %}
        """,
        active="broadcast",
        result=result,
    )


if __name__ == "__main__":
    logger.info("Starting dashboard on http://%s:%s", DASHBOARD_HOST, DASHBOARD_PORT)
    app.run(host=DASHBOARD_HOST, port=DASHBOARD_PORT, debug=True)
