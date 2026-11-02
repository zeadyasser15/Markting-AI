
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "marketing.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def initialize_database():
    with get_connection() as conn:

        conn.execute("PRAGMA foreign_keys = ON")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product TEXT NOT NULL,
                platform TEXT NOT NULL,
                audience TEXT NOT NULL,
                tone TEXT,
                language TEXT,
                goal TEXT,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS brands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                features TEXT,
                price TEXT,
                offer TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id),
                UNIQUE(brand_id, name)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand_id INTEGER NOT NULL,
                product_id INTEGER,
                goal TEXT,
                audience TEXT,
                budget REAL DEFAULT 0,
                start_date TEXT,
                end_date TEXT,
                status TEXT DEFAULT 'Draft',
                start_time TEXT,
                end_time TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS campaign_posts (
                campaign_id INTEGER NOT NULL,
                post_id INTEGER NOT NULL,
                PRIMARY KEY (campaign_id, post_id),
                FOREIGN KEY (campaign_id)
                    REFERENCES campaigns(id) ON DELETE CASCADE,
                FOREIGN KEY (post_id)
                    REFERENCES posts(id) ON DELETE CASCADE
            )
        """)

        # Add approval status to existing databases safely
        columns = [
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(posts)"
            ).fetchall()
        ]

        if "approval_status" not in columns:
            conn.execute("""
                ALTER TABLE posts
                ADD COLUMN approval_status TEXT
                NOT NULL DEFAULT 'Pending'
            """)

        # Add campaign scheduling columns to both new and existing databases.
        campaign_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(campaigns)"
            ).fetchall()
        }

        if "start_time" not in campaign_columns:
            conn.execute("""
                ALTER TABLE campaigns
                ADD COLUMN start_time TEXT
            """)

        if "end_time" not in campaign_columns:
            conn.execute("""
                ALTER TABLE campaigns
                ADD COLUMN end_time TEXT
            """)

# POSTS

def save_post(
    product,
    platform,
    audience,
    tone,
    language,
    goal,
    content
):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO posts (
                product, platform, audience,
                tone, language, goal, content
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            product, platform, audience,
            tone, language, goal, content
        ))

        return cursor.lastrowid


def get_all_posts():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                id,
                product,
                platform,
                content,
                approval_status,
                created_at
            FROM posts
            ORDER BY id DESC
        """).fetchall()


def delete_post(post_id):
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM posts WHERE id = ?",
            (post_id,)
        )
        return cursor.rowcount > 0


def update_post(post_id, content):
    with get_connection() as conn:
        result = conn.execute("""
            UPDATE posts
            SET content = ?, approval_status = 'Pending'
            WHERE id = ?
        """, (content, post_id))

        if result.rowcount == 0:
            return False

        conn.execute("""
            UPDATE campaigns
            SET status = 'Paused'
            WHERE status = 'Active'
            AND id IN (
                SELECT campaign_id
                FROM campaign_posts
                WHERE post_id = ?
            )
        """, (post_id,))

        return True
        
                
def update_post_status(post_id, status):
    allowed_statuses = ("Pending", "Approved", "Rejected")

    if status not in allowed_statuses:
        raise ValueError("Invalid approval status")

    with get_connection() as conn:
        result = conn.execute("""
            UPDATE posts
            SET approval_status = ?
            WHERE id = ?
        """, (status, post_id))

        if result.rowcount == 0:
            return False

        if status != "Approved":
            conn.execute("""
                UPDATE campaigns
                SET status = 'Paused'
                WHERE status = 'Active'
                AND id IN (
                    SELECT campaign_id
                    FROM campaign_posts
                    WHERE post_id = ?
                )
            """, (post_id,))

        return True
        
                
def get_pending_posts():
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, product, platform, content, created_at
            FROM posts
            WHERE approval_status = 'Pending'
            ORDER BY id DESC
        """).fetchall()        

# BRANDS

def save_brand(name, description=""):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO brands (name, description)
            VALUES (?, ?)
            ON CONFLICT(name) DO UPDATE SET
                description = excluded.description
        """, (name, description))

        row = conn.execute(
            "SELECT id FROM brands WHERE name = ?",
            (name,)
        ).fetchone()

        return row[0]


def get_all_brands():
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, name, description, created_at
            FROM brands
            ORDER BY name
        """).fetchall()


def get_brand(brand_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, name, description
            FROM brands
            WHERE id = ?
        """, (brand_id,)).fetchone()


# PRODUCTS

def save_product(
    brand_id,
    name,
    features="",
    price="",
    offer=""
):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO products (
                brand_id, name, features, price, offer
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(brand_id, name) DO UPDATE SET
                features = excluded.features,
                price = excluded.price,
                offer = excluded.offer
        """, (
            brand_id, name, features, price, offer
        ))

        row = conn.execute("""
            SELECT id FROM products
            WHERE brand_id = ? AND name = ?
        """, (brand_id, name)).fetchone()

        return row[0]


def get_all_products():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                products.id,
                products.name,
                brands.name,
                products.features,
                products.price,
                products.offer
            FROM products
            JOIN brands ON brands.id = products.brand_id
            ORDER BY brands.name, products.name
        """).fetchall()


def get_product(product_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                products.id,
                products.name,
                products.features,
                products.price,
                products.offer,
                brands.name,
                brands.description
            FROM products
            JOIN brands ON brands.id = products.brand_id
            WHERE products.id = ?
        """, (product_id,)).fetchone()


# CAMPAIGNS

def save_campaign(
    name,
    brand_id,
    product_id=None,
    goal="",
    audience="",
    budget=0,
    start_date=None,
    end_date=None,
    start_time=None,
    end_time=None
):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO campaigns (
                name, brand_id, product_id,
                goal, audience, budget,
                start_date, end_date,
                start_time, end_time
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name, brand_id, product_id,
            goal, audience, budget,
            start_date, end_date,
            start_time, end_time
        ))

        return cursor.lastrowid

def update_campaign(
    campaign_id,
    name,
    brand_id,
    product_id,
    goal,
    audience,
    budget,
    start_date,
    end_date,
    start_time,
    end_time
):
    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE campaigns
            SET
                name = ?,
                brand_id = ?,
                product_id = ?,
                goal = ?,
                audience = ?,
                budget = ?,
                start_date = ?,
                end_date = ?,
                start_time = ?,
                end_time = ?
            WHERE id = ?
        """, (
            name,
            brand_id,
            product_id,
            goal,
            audience,
            budget,
            start_date,
            end_date,
            start_time,
            end_time,
            campaign_id
        ))

        return cursor.rowcount > 0

def get_all_campaigns():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                campaigns.id,
                campaigns.name,
                brands.name,
                campaigns.goal,
                campaigns.status,
                campaigns.budget,
                campaigns.start_date,
                campaigns.end_date,
                campaigns.start_time,
                campaigns.end_time
            FROM campaigns
            JOIN brands ON brands.id = campaigns.brand_id
            ORDER BY campaigns.id DESC
        """).fetchall()
        

def get_scheduled_campaigns():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                id,
                start_date,
                start_time,
                end_date,
                end_time,
                status
            FROM campaigns
        """).fetchall()               

def get_campaign(campaign_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                id,
                name,
                brand_id,
                product_id,
                goal,
                audience,
                budget,
                start_date,
                end_date,
                status,
                created_at,
                start_time,
                end_time
            FROM campaigns
            WHERE id = ?
        """, (campaign_id,)).fetchone()

def update_campaign_status(campaign_id, status):
    allowed_statuses = {
        "Draft",
        "Active",
        "Paused",
        "Completed",
        "Cancelled"
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid campaign status")

    with get_connection() as conn:

        campaign = conn.execute("""
            SELECT id FROM campaigns
            WHERE id = ?
        """, (campaign_id,)).fetchone()

        if not campaign:
            return False

        if status == "Active":
            result = conn.execute("""
                SELECT
                    COUNT(*) AS total,
                    SUM(
                        CASE
                            WHEN posts.approval_status = 'Approved'
                            THEN 1 ELSE 0
                        END
                    ) AS approved
                FROM campaign_posts
                JOIN posts
                    ON posts.id = campaign_posts.post_id
                WHERE campaign_posts.campaign_id = ?
            """, (campaign_id,)).fetchone()

            total = result[0]
            approved = result[1] or 0

            if total == 0:
                raise ValueError(
                    "Cannot activate campaign without posts."
                )

            if approved != total:
                raise ValueError(
                    f"Cannot activate campaign: "
                    f"{approved}/{total} posts approved."
                )

        cursor = conn.execute("""
            UPDATE campaigns
            SET status = ?
            WHERE id = ?
        """, (status, campaign_id))

        return cursor.rowcount > 0


def link_post_to_campaign(campaign_id, post_id):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO campaign_posts (
                campaign_id, post_id
            )
            VALUES (?, ?)
        """, (campaign_id, post_id))

        return cursor.rowcount > 0


def get_campaign_posts(campaign_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                posts.id,
                posts.product,
                posts.platform,
                posts.content,
                posts.created_at
            FROM campaign_posts
            JOIN posts ON posts.id = campaign_posts.post_id
            WHERE campaign_posts.campaign_id = ?
            ORDER BY posts.id DESC
        """, (campaign_id,)).fetchall()


def get_campaign_statistics(campaign_id):
    with get_connection() as conn:
        campaign = conn.execute("""
            SELECT
                campaigns.id,
                campaigns.name,
                campaigns.status,
                campaigns.budget,
                brands.name
            FROM campaigns
            JOIN brands ON brands.id = campaigns.brand_id
            WHERE campaigns.id = ?
        """, (campaign_id,)).fetchone()

        if not campaign:
            return None

        stats = conn.execute("""
            SELECT
                COUNT(posts.id),
                SUM(CASE WHEN posts.approval_status = 'Approved'
                    THEN 1 ELSE 0 END),
                SUM(CASE WHEN posts.approval_status = 'Pending'
                    THEN 1 ELSE 0 END),
                SUM(CASE WHEN posts.approval_status = 'Rejected'
                    THEN 1 ELSE 0 END)
            FROM campaign_posts
            JOIN posts ON posts.id = campaign_posts.post_id
            WHERE campaign_posts.campaign_id = ?
        """, (campaign_id,)).fetchone()

        total, approved, pending, rejected = stats

        return {
            "id": campaign[0],
            "name": campaign[1],
            "status": campaign[2],
            "budget": campaign[3],
            "brand": campaign[4],
            "total": total,
            "approved": approved or 0,
            "pending": pending or 0,
            "rejected": rejected or 0
        }
