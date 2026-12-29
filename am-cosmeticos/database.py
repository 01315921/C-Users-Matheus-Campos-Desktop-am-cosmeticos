import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.environ.get("AM_DB_PATH", os.path.join(DATA_DIR, "am_cosmeticos.db"))


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, hex_hash = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), hex_hash)
    except Exception:
        return False


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS admin_sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            compare_at_price REAL DEFAULT 0,
            cost_price REAL DEFAULT 0,
            stock INTEGER NOT NULL DEFAULT 0,
            sku TEXT DEFAULT '',
            volume_ml TEXT DEFAULT '200ml',
            badge TEXT DEFAULT '',
            featured INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            olfactory_family TEXT DEFAULT 'Floral',
            intensity TEXT DEFAULT 'Moderada',
            fixation_hours TEXT DEFAULT '6h a 8h',
            occasion TEXT DEFAULT 'Dia a dia',
            gender TEXT DEFAULT 'Feminino',
            inspired_reference TEXT DEFAULT '',
            notes_top TEXT DEFAULT '',
            notes_heart TEXT DEFAULT '',
            notes_base TEXT DEFAULT '',
            description TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            sales_count INTEGER NOT NULL DEFAULT 0,
            rating_avg REAL NOT NULL DEFAULT 5.0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_code TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            customer_cpf TEXT DEFAULT '',
            shipping_cep TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            shipping_number TEXT NOT NULL,
            shipping_complement TEXT DEFAULT '',
            shipping_neighborhood TEXT DEFAULT '',
            shipping_city TEXT NOT NULL,
            shipping_state TEXT NOT NULL,
            shipping_method TEXT NOT NULL,
            shipping_days TEXT DEFAULT '',
            shipping_cost REAL NOT NULL DEFAULT 0,
            subtotal REAL NOT NULL,
            discount REAL NOT NULL DEFAULT 0,
            pix_discount REAL NOT NULL DEFAULT 0,
            total REAL NOT NULL,
            coupon_code TEXT DEFAULT '',
            payment_method TEXT NOT NULL,
            payment_status TEXT NOT NULL DEFAULT 'pending',
            payment_provider TEXT NOT NULL DEFAULT 'mercadopago_demo',
            payment_external_id TEXT DEFAULT '',
            pix_qr_code TEXT DEFAULT '',
            pix_qr_code_base64 TEXT DEFAULT '',
            checkout_url TEXT DEFAULT '',
            order_status TEXT NOT NULL DEFAULT 'recebido',
            tracking_code TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER,
            product_name TEXT NOT NULL,
            product_image TEXT DEFAULT '',
            unit_price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS coupons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            description TEXT DEFAULT '',
            discount_type TEXT NOT NULL DEFAULT 'percent',
            discount_value REAL NOT NULL,
            min_order REAL NOT NULL DEFAULT 0,
            max_uses INTEGER NOT NULL DEFAULT 0,
            uses_count INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT NOT NULL,
            verified_purchase INTEGER NOT NULL DEFAULT 1,
            approved INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS banners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subtitle TEXT DEFAULT '',
            cta_text TEXT DEFAULT 'Explorar Coleção',
            cta_link TEXT DEFAULT '#catalogo',
            badge_text TEXT DEFAULT 'Nova Coleção',
            image_url TEXT DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS newsletter (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT DEFAULT '',
            email TEXT UNIQUE NOT NULL,
            whatsapp TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS flash_sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            badge_text TEXT DEFAULT 'Relâmpago da Meia-Noite',
            discount_percent REAL NOT NULL DEFAULT 15,
            schedule_mode TEXT NOT NULL DEFAULT 'daily_midnight',
            daily_start_time TEXT DEFAULT '00:00',
            daily_end_time TEXT DEFAULT '06:00',
            start_at TEXT DEFAULT '',
            end_at TEXT DEFAULT '',
            apply_scope TEXT NOT NULL DEFAULT 'all',
            target_category TEXT DEFAULT '',
            target_product_ids TEXT DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1,
            show_countdown_before INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );
        """
    )

    conn.commit()
    seed_initial_data(conn)
    conn.close()


def seed_initial_data(conn: sqlite3.Connection):
    cur = conn.cursor()
    ts = now_iso()

    # 1. Default Admin User
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        default_user = os.environ.get("AM_ADMIN_USER", "admin@amcosmeticos.com.br")
        default_pass = os.environ.get("AM_ADMIN_PASSWORD", "amcosmeticos2026")
        cur.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Administrador A&M", default_user, hash_password(default_pass), "admin", ts),
        )

    # 2. Default Store Settings
    default_settings = {
        "store_name": "A&M Cosméticos",
        "tagline": "Perfumaria delicada e luxo acessível para todos os seus momentos",
        "announcement_bar": "Frete Grátis acima de R$ 149,90  •  5% OFF no Pix  •  Use o cupom BEMVINDO10",
        "whatsapp": "5511999999999",
        "instagram": "@amcosmeticos.oficial",
        "email": "contato@amcosmeticos.com.br",
        "origin_cep": "01310100",
        "local_delivery_city": "São Paulo",
        "local_delivery_fee": "12.90",
        "free_shipping_threshold": "149.90",
        "pix_discount_percent": "5",
        "max_installments": "3",
        "mp_mode": os.environ.get("MERCADOPAGO_MODE", "demo"),
        "mp_access_token": os.environ.get("MERCADOPAGO_ACCESS_TOKEN", ""),
        "mp_public_key": os.environ.get("MERCADOPAGO_PUBLIC_KEY", ""),
        "pix_key_fallback": "contato@amcosmeticos.com.br",
        "pix_merchant_name": "AM COSMETICOS",
        "pix_merchant_city": "SAO PAULO",
    }
    for k, v in default_settings.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, str(v)))

    # 3. Default Banners
    cur.execute("SELECT COUNT(*) FROM banners")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO banners (title, subtitle, cta_text, cta_link, badge_text, image_url, active, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, 1, 1)
            """,
            (
                "Sua pele perfumada com delicadeza o dia inteiro",
                "Body splashes envolventes, perfumes inspirados de alta fixação e hidratantes acetinados com preços que cabem na sua rotina.",
                "Ver Coleção",
                "#catalogo",
                "Coleção Assinatura A&M",
                "/static/images/hero-banner.svg",
            ),
        )

    # 4. Default Products (12 curated retail items)
    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] == 0:
        products = [
            (
                "Body Splash Baunilha & Cashmere",
                "body-splash-baunilha-cashmere",
                "Body Splash",
                36.90,
                49.90,
                14.50,
                42,
                "AM-BS-001",
                "200ml",
                "Mais Vendido",
                1,
                1,
                "Gourmand",
                "Moderada",
                "5h a 7h",
                "Dia a dia & Aconchego",
                "Feminino",
                "Perfil olfativo semelhante a Bare Vanilla / Baunilha Cremosa",
                "Flor de Pera, Orquídea Branca",
                "Baunilha de Madagascar, Leite de Amêndoas",
                "Madeira de Cashmere, Musk Suave, Âmbar Claro",
                "Um abraço quentinho em forma de bruma perfumada. Combina baunilha cremosa com toque aveludado de cashmere, deixando um rastro doce sem ser enjoativo — perfeito para pós-banho e uso diário.",
                "/static/images/prod-baunilha.svg",
                184,
                4.9,
            ),
            (
                "Body Splash Frutas Vermelhas & Chantilly",
                "body-splash-frutas-vermelhas-chantilly",
                "Body Splash",
                34.90,
                46.90,
                13.80,
                35,
                "AM-BS-002",
                "200ml",
                "Queridinho",
                1,
                1,
                "Frutal",
                "Moderada",
                "4h a 6h",
                "Dia a dia & Verão",
                "Feminino",
                "Perfil alegre e suculento estilo Velvet Petals / Morango & Framboesa",
                "Framboesa Fresca, Morango Silvestre, Amora",
                "Pétalas de Rosa, Jasmim Suave",
                "Chantilly Cremoso, Algodão-Doce, Almíscar Branco",
                "Refrescante, alegre e irresistivelmente feminino. Abre com frutas vermelhas suculentas e evolui para um fundo cremoso suave que rende elogios por onde você passa.",
                "/static/images/prod-frutas-vermelhas.svg",
                156,
                4.8,
            ),
            (
                "Body Splash Pêssego & Champagne Glow",
                "body-splash-pessego-champagne-glow",
                "Body Splash",
                39.90,
                52.90,
                16.00,
                28,
                "AM-BS-003",
                "200ml",
                "Com Brilho Suave",
                1,
                1,
                "Frutal",
                "Suave",
                "4h a 6h",
                "Festas & Passeios",
                "Feminino",
                "Estilo Champagne Toast — borbulhante e iluminador",
                "Nectarina, Pêssego Branco, Acorde Champagne Rosé",
                "Frésia Branca, Flor de Laranjeira",
                "Açúcar Cristal, Sândalo Macio",
                "Bruma corporal iluminadora com micropartículas douradas super delicadas que deixam a pele viçosa e com fragrância borbulhante de pêssego e champagne rosé.",
                "/static/images/prod-pessego-champagne.svg",
                119,
                4.9,
            ),
            (
                "Body Splash Brisa de Algodão & Peônia",
                "body-splash-brisa-algodao-peonia",
                "Body Splash",
                29.90,
                39.90,
                11.90,
                50,
                "AM-BS-004",
                "200ml",
                "Preço Especial",
                0,
                1,
                "Fresco",
                "Suave",
                "4h a 5h",
                "Pós-Banho & Trabalho",
                "Feminino",
                "Sensação limpa de banho tomado com toque floral macio",
                "Bergamota Suave, Folhas Verdes, Flor de Algodão",
                "Peônia Rosada, Lírio do Vale",
                "Musk Branco, Cedro Claro",
                "A escolha perfeita para quem ama cheiro de pele limpa, fresca e delicada. Ideal para dias quentes, academia, escritório ou antes de dormir.",
                "/static/images/prod-algodao.svg",
                97,
                4.8,
            ),
            (
                "Eau de Parfum Flor de Cerejeira & Rosa",
                "eau-de-parfum-flor-de-cerejeira",
                "Perfumes",
                59.90,
                79.90,
                24.00,
                24,
                "AM-PF-001",
                "50ml",
                "Alta Fixação",
                1,
                1,
                "Floral",
                "Marcante",
                "8h a 10h",
                "Romântico & Eventos",
                "Feminino",
                "Inspirado na perfumaria floral francesa (Miss Dior / Blooming)",
                "Mandarina Siciliana, Lichia, Flor de Cerejeira",
                "Peônia Imperial, Rosa Damascena, Magnólia",
                "Almíscar Aveludado, Patchouli Limpo, Âmbar Branco",
                "Sofisticação romântica em um frasco delicado. Floral luminoso com excelente fixação na pele e na roupa — transforma qualquer produção em presença inesquecível.",
                "/static/images/prod-flor-cerejeira.svg",
                142,
                5.0,
            ),
            (
                "Eau de Parfum Âmbar Veludo & Baunilha",
                "eau-de-parfum-ambar-veludo",
                "Perfumes",
                69.90,
                89.90,
                27.50,
                19,
                "AM-PF-002",
                "50ml",
                "Lançamento",
                1,
                1,
                "Amadeirado",
                "Marcante",
                "10h a 12h",
                "Noite & Ocasiões Especiais",
                "Unissex",
                "Inspirado na alta perfumaria oriental-amadeirada (Baccarat / Scandal)",
                "Açafrão Suave, Pimenta Rosa, Bergamota",
                "Jasmim Sambac, Flor de Laranjeira, Mel Dourado",
                "Âmbar Quente, Fava Tonka, Baunilha Bourbon, Cedro",
                "Envolvente, elegante e memorável. Uma assinatura sofisticada que equilibra o calor do âmbar com doçura refinada e madeiras nobres, com projeção impecável.",
                "/static/images/prod-amadeirado-chic.svg",
                108,
                4.9,
            ),
            (
                "Eau de Parfum Doce Encanto Gourmand",
                "eau-de-parfum-doce-encanto",
                "Perfumes",
                54.90,
                72.90,
                21.50,
                31,
                "AM-PF-003",
                "50ml",
                "Oferta",
                0,
                1,
                "Gourmand",
                "Marcante",
                "8h a 10h",
                "Noite & Encontros",
                "Feminino",
                "Inspirado em clássicos adocicados (La Vie Est Belle / Good Girl)",
                "Pera Caramelizada, Cassis",
                "Íris Elegante, Jasmim Branco, Flor de Laranjeira",
                "Pralinê, Baunilha Cremosa, Fava Tonka",
                "Doce na medida certa, feminino e sedutor. Pensado para mulheres que gostam de deixar um rastro elogiado do início ao fim do dia.",
                "/static/images/prod-doce-encanto.svg",
                131,
                4.9,
            ),
            (
                "Eau de Parfum Cedro & Bergamota Noir",
                "eau-de-parfum-cedro-bergamota",
                "Perfumes",
                64.90,
                84.90,
                25.00,
                22,
                "AM-PF-004",
                "50ml",
                "Masculino",
                0,
                1,
                "Amadeirado",
                "Marcante",
                "8h a 10h",
                "Trabalho & Noite",
                "Masculino",
                "Inspirado em amadeirados frescos modernos (Sauvage / Bleu)",
                "Bergamota da Calábria, Limão Siciliano, Pimenta",
                "Lavanda Francesa, Gerânio, Vetiver",
                "Cedro Atlas, Ambroxan, Sândalo",
                "Elegância masculina com frescor cítrico na abertura e base amadeirada limpa de longa duração. Versátil para o trabalho ou eventos noturnos.",
                "/static/images/prod-cedro-noir.svg",
                76,
                4.8,
            ),
            (
                "Creme Hidratante Seda de Rosas & Karité",
                "creme-hidratante-seda-de-rosas",
                "Hidratantes",
                38.90,
                49.90,
                15.00,
                38,
                "AM-HD-001",
                "250g",
                "Toque Seco",
                1,
                1,
                "Floral",
                "Suave",
                "24h hidratação",
                "Dia a dia & Pós-Banho",
                "Feminino",
                "Textura manteiga leve que potencializa a fixação do body splash",
                "Pétalas de Rosa Branca, Pêssego Suave",
                "Peônia, Leite de Aveia",
                "Manteiga de Karité, Musk Delicado",
                "Hidratação intensa com toque aveludado e absorção rápida — não deixa a pele pegajosa e ajuda seu body splash ou perfume a durar muito mais tempo.",
                "/static/images/prod-hidratante.svg",
                114,
                4.9,
            ),
            (
                "Óleo Corporal Iluminador Flor de Baunilha",
                "oleo-corporal-iluminador-baunilha",
                "Hidratantes",
                44.90,
                58.90,
                18.20,
                15,
                "AM-HD-002",
                "120ml",
                "Glow Natural",
                0,
                1,
                "Gourmand",
                "Moderada",
                "6h a 8h",
                "Festas & Verão",
                "Feminino",
                "Brilho acetinado champagne com nutrição de óleos vegetais",
                "Flor de Amêndoa, Coco Suave",
                "Baunilha Quente, Jasmim",
                "Óleo de Rosa Mosqueta, Âmbar Dourado",
                "Óleo seco iluminador com vitamina E e óleo de rosa mosqueta. Nutre profundamente e entrega um brilho delicado que valoriza colo, braços e pernas.",
                "/static/images/prod-oleo-glow.svg",
                64,
                5.0,
            ),
            (
                "Kit Presente Encanto A&M (Splash + Mini Parfum + Creme)",
                "kit-presente-encanto-am",
                "Kits Presente",
                99.90,
                134.70,
                42.00,
                18,
                "AM-KT-001",
                "Kit 3 itens",
                "Economize R$ 34",
                1,
                1,
                "Floral",
                "Moderada",
                "Camadas 8h+",
                "Presente & Datas Especiais",
                "Feminino",
                "Caixa rígida presenteável com laço de cetim rosé pronta para encantar",
                "Frutas Vermelhas, Flor de Cerejeira",
                "Peônia Rosada, Baunilha Suave",
                "Musk Branco, Cashmere",
                "Nosso presente mais pedido! Acompanha 1 Body Splash 200ml, 1 Mini Eau de Parfum 15ml para levar na bolsa e 1 Creme Hidratante para Mãos em caixa rígida com laço de cetim.",
                "/static/images/prod-kit-presente.svg",
                95,
                5.0,
            ),
            (
                "Trio Body Splash A&M (Escolha seu Humor)",
                "trio-body-splash-am",
                "Kits Presente",
                89.90,
                111.70,
                38.00,
                20,
                "AM-KT-002",
                "3x 200ml",
                "Leve 3 p/ R$ 89,90",
                1,
                1,
                "Frutal",
                "Moderada",
                "5h a 7h",
                "Dia a dia & Presente",
                "Feminino",
                "Os 3 campeões de venda juntos com desconto exclusivo",
                "Baunilha, Frutas Vermelhas, Pêssego Champagne",
                "Orquídea, Rosa, Frésia Branca",
                "Cashmere, Chantilly, Açúcar Cristal",
                "Leve os três Body Splashes mais amados da A&M Cosméticos juntos (Baunilha & Cashmere, Frutas Vermelhas & Chantilly e Pêssego & Champagne Glow) com super desconto de combo.",
                "/static/images/prod-trio-splash.svg",
                138,
                4.9,
            ),
        ]

        cur.executemany(
            """
            INSERT INTO products (
                name, slug, category, price, compare_at_price, cost_price, stock, sku, volume_ml,
                badge, featured, active, olfactory_family, intensity, fixation_hours, occasion, gender,
                inspired_reference, notes_top, notes_heart, notes_base, description, image_url,
                sales_count, rating_avg, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [(*p, ts, ts) for p in products],
        )

    # 5. Default Coupons
    cur.execute("SELECT COUNT(*) FROM coupons")
    if cur.fetchone()[0] == 0:
        coupons = [
            ("BEMVINDO10", "10% OFF na primeira compra", "percent", 10.0, 50.0, 0, 14, 1, ts),
            ("AM15", "15% OFF em compras acima de R$ 120", "percent", 15.0, 120.0, 200, 8, 1, ts),
            ("MIMOS20", "R$ 20 de desconto acima de R$ 150", "fixed", 20.0, 150.0, 100, 5, 1, ts),
        ]
        cur.executemany(
            """
            INSERT INTO coupons (code, description, discount_type, discount_value, min_order, max_uses, uses_count, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            coupons,
        )

    # 6. Default Reviews
    cur.execute("SELECT COUNT(*) FROM reviews")
    if cur.fetchone()[0] == 0:
        reviews = [
            (1, "Camila Ferreira", 5, "Cheiro maravilhoso de baunilha chique! Passo depois do banho e ainda sinto na roupa no dia seguinte. A embalagem chegou super caprichada.", 1, 1, ts),
            (1, "Juliana Rocha", 5, "Pelo preço eu não esperava tanta fixação! Já é meu segundo frasco, ganhou de vários body splashes importados.", 1, 1, ts),
            (2, "Beatriz Almeida", 5, "Doce e fresquinho ao mesmo tempo! Todo mundo no trabalho pergunta qual perfume estou usando.", 1, 1, ts),
            (3, "Larissa Mendes", 5, "O brilho dele na pele fica super delicado, não transfere na roupa e o cheirinho de pêssego com champagne é viciante!", 1, 1, ts),
            (5, "Mariana Souza", 5, "Fixou mais de 9 horas na minha pele! Frasco lindo, delicado e chegou super rápido com um recadinho fofo da A&M.", 1, 1, ts),
            (6, "Rafael & Aline", 5, "Compramos o Âmbar Veludo para dividir e ambos amamos. Cheiro de perfume importado caríssimo por um valor justo.", 1, 1, ts),
            (11, "Fernanda Costa", 5, "Dei o Kit Encanto de presente para minha mãe e ela chorou de emoção. A caixa com laço rosé é impecável!", 1, 1, ts),
            (12, "Amanda Oliveira", 5, "O Trio de Body Splash compensa demais! Cada dia uso um diferente dependendo do meu humor.", 1, 1, ts),
        ]
        cur.executemany(
            """
            INSERT INTO reviews (product_id, customer_name, rating, comment, verified_purchase, approved, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            reviews,
        )

    # 7. Default Sample Orders (so Admin Dashboard & Tracking have real examples right away)
    cur.execute("SELECT COUNT(*) FROM orders")
    if cur.fetchone()[0] == 0:
        d1 = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S")
        d2 = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        d3 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        sample_orders = [
            (
                "AM-2026-1001", "Camila Ferreira", "camila.ferreira@exemplo.com", "11987654321", "12345678901",
                "01310-100", "Av. Paulista", "1000", "Apto 42", "Bela Vista", "São Paulo", "SP",
                "Frete Grátis A&M", "2 a 4 dias úteis", 0.0, 159.80, 15.98, 7.19, 136.63, "BEMVINDO10",
                "pix", "approved", "mercadopago_demo", "MP-DEMO-1001", "", "", "",
                "entregue", "BR984512301SP", "Pedido entregue e elogiado pela cliente", d1, d2,
                [
                    (11, "Kit Presente Encanto A&M (Splash + Mini Parfum + Creme)", "/static/images/prod-kit-presente.svg", 99.90, 1, 99.90),
                    (5, "Eau de Parfum Flor de Cerejeira & Rosa", "/static/images/prod-flor-cerejeira.svg", 59.90, 1, 59.90),
                ],
            ),
            (
                "AM-2026-1002", "Beatriz Almeida", "beatriz.almeida@exemplo.com", "21998877665", "98765432100",
                "22041-001", "Av. Atlântica", "450", "Bloco B", "Copacabana", "Rio de Janeiro", "RJ",
                "SEDEX (Correios)", "2 a 4 dias úteis", 24.90, 89.90, 0.0, 0.0, 114.80, "",
                "card", "approved", "mercadopago_demo", "MP-DEMO-1002", "", "", "",
                "enviado", "BR772190445RJ", "Embalar com papel de seda extra", d2, d3,
                [
                    (12, "Trio Body Splash A&M (Escolha seu Humor)", "/static/images/prod-trio-splash.svg", 89.90, 1, 89.90),
                ],
            ),
            (
                "AM-2026-1003", "Larissa Mendes", "larissa.mendes@exemplo.com", "31991234567", "45678912300",
                "30130-010", "Praça Sete de Setembro", "120", "", "Centro", "Belo Horizonte", "MG",
                "PAC (Correios)", "5 a 8 dias úteis", 18.90, 75.80, 0.0, 3.79, 90.91, "",
                "pix", "approved", "mercadopago_demo", "MP-DEMO-1003", "", "", "",
                "preparando", "", "Aguardando postagem", d3, d3,
                [
                    (1, "Body Splash Baunilha & Cashmere", "/static/images/prod-baunilha.svg", 36.90, 1, 36.90),
                    (9, "Creme Hidratante Seda de Rosas & Karité", "/static/images/prod-hidratante.svg", 38.90, 1, 38.90),
                ],
            ),
        ]

        for order in sample_orders:
            items = order[-1]
            cur.execute(
                """
                INSERT INTO orders (
                    order_code, customer_name, customer_email, customer_phone, customer_cpf,
                    shipping_cep, shipping_address, shipping_number, shipping_complement,
                    shipping_neighborhood, shipping_city, shipping_state, shipping_method,
                    shipping_days, shipping_cost, subtotal, discount, pix_discount, total,
                    coupon_code, payment_method, payment_status, payment_provider, payment_external_id,
                    pix_qr_code, pix_qr_code_base64, checkout_url, order_status, tracking_code,
                    notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                order[:-1],
            )
            order_id = cur.lastrowid
            for it in items:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, product_image, unit_price, quantity, subtotal)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, *it),
                )

    # 8. Sample Newsletter Leads
    cur.execute("SELECT COUNT(*) FROM newsletter")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO newsletter (name, email, whatsapp, created_at) VALUES (?, ?, ?, ?)",
            [
                ("Camila Ferreira", "camila.ferreira@exemplo.com", "11987654321", ts),
                ("Amanda Oliveira", "amanda.oliveira@exemplo.com", "11977665544", ts),
            ],
        )

    # 9. Default Midnight Flash Sale Schedule (00:00 -> 06:00 Horário de Brasília)
    cur.execute("SELECT COUNT(*) FROM flash_sales")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO flash_sales (
                name, badge_text, discount_percent, schedule_mode,
                daily_start_time, daily_end_time, start_at, end_at,
                apply_scope, target_category, target_product_ids,
                active, show_countdown_before, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Relâmpago da Meia-Noite A&M",
                "Relâmpago da Meia-Noite",
                15.0,
                "daily_midnight",
                "00:00",
                "06:00",
                "",
                "",
                "all",
                "",
                "",
                1,
                1,
                ts,
            ),
        )

    conn.commit()


def get_settings(conn: sqlite3.Connection) -> dict:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {row["key"]: row["value"] for row in rows}


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO admin_sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (token, user_id, expires, now_iso()),
    )
    conn.commit()
    return token


def validate_session(conn: sqlite3.Connection, token: str):
    if not token:
        return None
    row = conn.execute(
        """
        SELECT s.token, s.expires_at, u.id, u.name, u.email, u.role
        FROM admin_sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token = ?
        """,
        (token,),
    ).fetchone()
    if not row:
        return None
    if row["expires_at"] < now_iso():
        conn.execute("DELETE FROM admin_sessions WHERE token = ?", (token,))
        conn.commit()
        return None
    return dict(row)
