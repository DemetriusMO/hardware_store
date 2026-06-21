--
-- PostgreSQL database dump
--

-- Dumped from database version 15.3
-- Dumped by pg_dump version 15.3

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
-- Name: callback_request; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.callback_request (
    id integer NOT NULL,
    name character varying(120),
    phone character varying(50) NOT NULL,
    preferred_time character varying(120),
    comment text,
    status character varying(30),
    created_at timestamp without time zone
);


ALTER TABLE public.callback_request OWNER TO postgres;

--
-- Name: callback_request_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.callback_request_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.callback_request_id_seq OWNER TO postgres;

--
-- Name: callback_request_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.callback_request_id_seq OWNED BY public.callback_request.id;


--
-- Name: category; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.category (
    id integer NOT NULL,
    name character varying(120) NOT NULL,
    slug character varying(120) NOT NULL
);


ALTER TABLE public.category OWNER TO postgres;

--
-- Name: category_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.category_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.category_id_seq OWNER TO postgres;

--
-- Name: category_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.category_id_seq OWNED BY public.category.id;


--
-- Name: favorite_item; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.favorite_item (
    id integer NOT NULL,
    user_id integer NOT NULL,
    product_id integer NOT NULL,
    created_at timestamp without time zone NOT NULL
);


ALTER TABLE public.favorite_item OWNER TO postgres;

--
-- Name: favorite_item_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.favorite_item_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.favorite_item_id_seq OWNER TO postgres;

--
-- Name: favorite_item_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.favorite_item_id_seq OWNED BY public.favorite_item.id;


--
-- Name: news; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.news (
    id integer NOT NULL,
    title character varying(200) NOT NULL,
    body text NOT NULL,
    is_published boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.news OWNER TO postgres;

--
-- Name: news_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.news_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.news_id_seq OWNER TO postgres;

--
-- Name: news_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.news_id_seq OWNED BY public.news.id;


--
-- Name: notification; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.notification (
    id integer NOT NULL,
    user_id integer NOT NULL,
    message character varying(255) NOT NULL,
    is_read boolean,
    created_at timestamp without time zone
);


ALTER TABLE public.notification OWNER TO postgres;

--
-- Name: notification_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.notification_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.notification_id_seq OWNER TO postgres;

--
-- Name: notification_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.notification_id_seq OWNED BY public.notification.id;


--
-- Name: order; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."order" (
    id integer NOT NULL,
    created_at timestamp without time zone,
    status character varying(32),
    customer_name character varying(200) NOT NULL,
    phone character varying(50),
    email character varying(255),
    address text,
    promo_code character varying(64),
    discount_amount numeric(10,2) NOT NULL,
    user_id integer NOT NULL
);


ALTER TABLE public."order" OWNER TO postgres;

--
-- Name: order_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.order_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.order_id_seq OWNER TO postgres;

--
-- Name: order_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.order_id_seq OWNED BY public."order".id;


--
-- Name: order_item; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.order_item (
    id integer NOT NULL,
    order_id integer NOT NULL,
    product_id integer NOT NULL,
    product_name character varying(200) NOT NULL,
    price numeric(10,2) NOT NULL,
    quantity integer NOT NULL
);


ALTER TABLE public.order_item OWNER TO postgres;

--
-- Name: order_item_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.order_item_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.order_item_id_seq OWNER TO postgres;

--
-- Name: order_item_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.order_item_id_seq OWNED BY public.order_item.id;


--
-- Name: order_status_history; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.order_status_history (
    id integer NOT NULL,
    order_id integer NOT NULL,
    old_status character varying(32),
    new_status character varying(32) NOT NULL,
    comment text,
    changed_by_user_id integer,
    created_at timestamp without time zone NOT NULL
);


ALTER TABLE public.order_status_history OWNER TO postgres;

--
-- Name: order_status_history_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.order_status_history_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.order_status_history_id_seq OWNER TO postgres;

--
-- Name: order_status_history_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.order_status_history_id_seq OWNED BY public.order_status_history.id;


--
-- Name: product; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.product (
    id integer NOT NULL,
    name character varying(200) NOT NULL,
    slug character varying(200) NOT NULL,
    description text,
    price numeric(10,2) NOT NULL,
    stock integer,
    image_url character varying(500),
    category_id integer NOT NULL
);


ALTER TABLE public.product OWNER TO postgres;

--
-- Name: product_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.product_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.product_id_seq OWNER TO postgres;

--
-- Name: product_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.product_id_seq OWNED BY public.product.id;


--
-- Name: product_image; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.product_image (
    id integer NOT NULL,
    product_id integer NOT NULL,
    image_url character varying(500) NOT NULL,
    sort_order integer NOT NULL,
    created_at timestamp without time zone NOT NULL
);


ALTER TABLE public.product_image OWNER TO postgres;

--
-- Name: product_image_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.product_image_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.product_image_id_seq OWNER TO postgres;

--
-- Name: product_image_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.product_image_id_seq OWNED BY public.product_image.id;


--
-- Name: product_review; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.product_review (
    id integer NOT NULL,
    product_id integer NOT NULL,
    user_id integer NOT NULL,
    rating integer NOT NULL,
    title character varying(200),
    body text,
    is_approved boolean NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);


ALTER TABLE public.product_review OWNER TO postgres;

--
-- Name: product_review_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.product_review_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.product_review_id_seq OWNER TO postgres;

--
-- Name: product_review_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.product_review_id_seq OWNED BY public.product_review.id;


--
-- Name: promo_code; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.promo_code (
    id integer NOT NULL,
    code character varying(64) NOT NULL,
    description character varying(255),
    discount_type character varying(16) NOT NULL,
    discount_value numeric(10,2) NOT NULL,
    min_order_amount numeric(10,2) NOT NULL,
    is_active boolean NOT NULL,
    starts_at timestamp without time zone,
    ends_at timestamp without time zone,
    usage_limit integer,
    used_count integer NOT NULL,
    created_at timestamp without time zone NOT NULL
);


ALTER TABLE public.promo_code OWNER TO postgres;

--
-- Name: promo_code_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.promo_code_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.promo_code_id_seq OWNER TO postgres;

--
-- Name: promo_code_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.promo_code_id_seq OWNED BY public.promo_code.id;


--
-- Name: user; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."user" (
    id integer NOT NULL,
    username character varying(120) NOT NULL,
    email character varying(255),
    password_hash character varying(255) NOT NULL,
    is_admin boolean,
    role character varying(32) NOT NULL,
    full_name character varying(200),
    phone character varying(50),
    default_address text
);


ALTER TABLE public."user" OWNER TO postgres;

--
-- Name: user_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.user_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.user_id_seq OWNER TO postgres;

--
-- Name: user_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.user_id_seq OWNED BY public."user".id;


--
-- Name: callback_request id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.callback_request ALTER COLUMN id SET DEFAULT nextval('public.callback_request_id_seq'::regclass);


--
-- Name: category id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category ALTER COLUMN id SET DEFAULT nextval('public.category_id_seq'::regclass);


--
-- Name: favorite_item id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.favorite_item ALTER COLUMN id SET DEFAULT nextval('public.favorite_item_id_seq'::regclass);


--
-- Name: news id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.news ALTER COLUMN id SET DEFAULT nextval('public.news_id_seq'::regclass);


--
-- Name: notification id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.notification ALTER COLUMN id SET DEFAULT nextval('public.notification_id_seq'::regclass);


--
-- Name: order id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."order" ALTER COLUMN id SET DEFAULT nextval('public.order_id_seq'::regclass);


--
-- Name: order_item id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_item ALTER COLUMN id SET DEFAULT nextval('public.order_item_id_seq'::regclass);


--
-- Name: order_status_history id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_status_history ALTER COLUMN id SET DEFAULT nextval('public.order_status_history_id_seq'::regclass);


--
-- Name: product id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product ALTER COLUMN id SET DEFAULT nextval('public.product_id_seq'::regclass);


--
-- Name: product_image id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_image ALTER COLUMN id SET DEFAULT nextval('public.product_image_id_seq'::regclass);


--
-- Name: product_review id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_review ALTER COLUMN id SET DEFAULT nextval('public.product_review_id_seq'::regclass);


--
-- Name: promo_code id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.promo_code ALTER COLUMN id SET DEFAULT nextval('public.promo_code_id_seq'::regclass);


--
-- Name: user id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."user" ALTER COLUMN id SET DEFAULT nextval('public.user_id_seq'::regclass);


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
3b4c5d6e7f8a
\.


--
-- Data for Name: callback_request; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.callback_request (id, name, phone, preferred_time, comment, status, created_at) FROM stdin;
\.


--
-- Data for Name: category; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.category (id, name, slug) FROM stdin;
1	Сад и огород	sad-i-ogorod
2	Грунты и рассада	grunty-i-rassada
3	Инструменты и комплектующие	instrumenty-i-komplektuyushchie
4	Бытовая химия	bytovaya-himiya
5	Посуда и кухня	posuda-i-kuhnya
6	Товары для дома	tovary-dlya-doma
7	Сантехника	santehnika
8	Освещение	osveshchenie
\.


--
-- Data for Name: favorite_item; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.favorite_item (id, user_id, product_id, created_at) FROM stdin;
\.


--
-- Data for Name: news; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.news (id, title, body, is_published, created_at) FROM stdin;
\.


--
-- Data for Name: notification; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.notification (id, user_id, message, is_read, created_at) FROM stdin;
\.


--
-- Data for Name: order; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public."order" (id, created_at, status, customer_name, phone, email, address, promo_code, discount_amount, user_id) FROM stdin;
\.


--
-- Data for Name: order_item; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.order_item (id, order_id, product_id, product_name, price, quantity) FROM stdin;
\.


--
-- Data for Name: order_status_history; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.order_status_history (id, order_id, old_status, new_status, comment, changed_by_user_id, created_at) FROM stdin;
\.


--
-- Data for Name: product; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.product (id, name, slug, description, price, stock, image_url, category_id) FROM stdin;
1	Биосостав Доктор Робик для выгребных ям 75 г	doktor-robik-75g	Средство для выгребных ям и септиков.	249.00	14	/static/uploads/products/001_biosostav-doktor-robik-dlya-vygrebnyh-yam-75-g.png	4
2	Кисть радиаторная Euro 38 мм	kist-radiatornaya-euro-38	Кисть радиаторная для покрасочных работ.	129.00	20	/static/uploads/products/002_kist-radiatornaya-euro-38-mm.png	3
3	Кисть радиаторная Euro 50 мм	kist-radiatornaya-euro-50	Кисть радиаторная для покрасочных работ.	149.00	18	/static/uploads/products/003_kist-radiatornaya-euro-50-mm.png	3
4	Черенок для грабель 1.5 м	cherenok-dlya-grabel-15m	Деревянный черенок диаметром 30 мм.	179.00	25	/static/uploads/products/004_cherenok-dlya-grabel-1-5-m.png	3
5	Грунт для орхидей 2.5 л	grunt-dlya-orhidey-25l	Питательный грунт для орхидей.	109.00	12	/static/uploads/products/005_grunt-dlya-orhidey-2-5-l.png	2
10	Кассета для рассады	kasseta-dlya-rassady	Кассета для выращивания рассады.	69.00	35	/static/uploads/products/010_kasseta-dlya-rassady.png	2
6	Здравень Аква для рассады 250 мл	zdraven-akva-250ml	Жидкое удобрение для рассады.	119.00	10	/static/uploads/products/006_zdraven-akva-dlya-rassady-250-ml.png	1
7	Грунт универсальный 25 л	grunt-universalnyy-25l	Универсальный питательный грунт.	229.00	30	/static/uploads/products/007_grunt-universalnyy-25-l.png	2
8	Грунт универсальный 50 л	grunt-universalnyy-50l	Универсальный питательный грунт.	399.00	18	/static/uploads/products/008_grunt-universalnyy-50-l.png	2
9	Горшок для рассады квадратный 0.25 л	gorshok-dlya-rassady-025l	Пластиковый горшок для рассады.	19.00	90	/static/uploads/products/009_gorshok-dlya-rassady-kvadratnyy-0-25-l.png	2
11	Поддон для кассеты	poddon-dlya-kassety	Поддон для кассет под рассаду.	39.00	35	/static/uploads/products/011_poddon-dlya-kassety.png	2
12	Комплект запасных пружин для секаторов	pruzhiny-dlya-sekatorov	Запасные пружины для садовых секаторов.	89.00	14	/static/uploads/products/012_komplekt-zapasnyh-pruzhin-dlya-sekatorov.png	3
13	Тележка багажная	telezhka-bagazhnaya	Складная багажная тележка для дома и дачи.	2290.00	4	/static/uploads/products/013_telezhka-bagazhnaya.png	6
14	Таз пластиковый 10 л	taz-plastikovyy-10l	Прочный хозяйственный таз.	199.00	16	/static/uploads/products/014_taz-plastikovyy-10-l.png	6
15	Таз оцинкованный	taz-ocinkovannyy	Оцинкованный таз для хозяйственных нужд.	499.00	7	/static/uploads/products/015_taz-otsinkovannyy.png	6
16	Ваза для цветов	vaza-dlya-cvetov	Декоративная ваза для дома.	349.00	8	/static/uploads/products/016_vaza-dlya-tsvetov.png	6
17	Опрыскиватель садовый	opryskivatel-sadovyy	Ручной опрыскиватель для сада и огорода.	529.00	9	/static/uploads/products/017_opryskivatel-sadovyy.png	1
18	Клей Универсальный Момент	kley-moment-universalnyy	Универсальный бытовой клей.	139.00	22	/static/uploads/products/018_kley-universalnyy-moment.png	4
19	Супер клей	super-kley	Быстросохнущий супер клей.	69.00	30	/static/uploads/products/019_super-kley.png	4
20	Ацетон	aceton	Растворитель для хозяйственных работ.	159.00	11	/static/uploads/products/020_atseton.png	4
21	Садовая паста	sadovaya-pasta	Средство для обработки срезов деревьев.	119.00	13	/static/uploads/products/021_sadovaya-pasta.png	1
22	Стремянка	stremyanka	Универсальная бытовая стремянка.	2990.00	3	/static/uploads/products/022_stremyanka.png	6
23	Железный купорос 20 г	zheleznyy-kuporos-20g	Средство для защиты растений.	49.00	25	/static/uploads/products/023_zheleznyy-kuporos-20-g.png	1
24	Медный купорос	mednyy-kuporos	Средство для защиты растений и сада.	59.00	25	/static/uploads/products/024_mednyy-kuporos.png	1
25	Атлет 1.5 мл	atlet-15ml	Регулятор роста растений.	39.00	40	/static/uploads/products/025_atlet-1-5-ml.png	1
26	Блинница	blinnica	Посуда для приготовления блинов.	899.00	6	/static/uploads/products/026_blinnitsa.png	5
27	Сковорода 24 см	skovoroda-24sm	Универсальная сковорода.	1290.00	5	/static/uploads/products/027_skovoroda-24-sm.png	5
28	Сковорода 26 см	skovoroda-26sm	Универсальная сковорода.	1390.00	5	/static/uploads/products/028_skovoroda-26-sm.png	5
29	Крышка 24 см	kryshka-24sm	Стеклянная крышка для посуды.	390.00	10	/static/uploads/products/029_kryshka-24-sm.png	5
30	Маслёнка	maslenka	Настольная маслёнка для кухни.	249.00	8	/static/uploads/products/030_maslenka.png	5
31	Тёрка кухонная	terka-kuhonnaya	Металлическая тёрка для кухни.	199.00	15	/static/uploads/products/031_terka-kuhonnaya.png	5
32	Доска разделочная	doska-razdelochnaya	Разделочная доска для кухни.	229.00	12	/static/uploads/products/032_doska-razdelochnaya.png	5
33	Ложка для обуви	lozhka-dlya-obuvi	Металлическая ложка для обуви.	99.00	18	/static/uploads/products/033_lozhka-dlya-obuvi.png	6
34	Корзина хозяйственная	korzina-hozyaystvennaya	Пластиковая корзина для дома.	329.00	9	/static/uploads/products/034_korzina-hozyaystvennaya.png	6
35	Сетка в раковину	setka-v-rakovinu	Сетка-фильтр для раковины.	29.00	50	/static/uploads/products/035_setka-v-rakovinu.png	7
36	Счётчик воды	schetchik-vody	Бытовой счётчик воды.	1490.00	4	/static/uploads/products/036_schetchik-vody.png	7
37	Щётка для мытья	shchetka-dlya-mytya	Щётка для хозяйственной уборки.	119.00	15	/static/uploads/products/037_schetka-dlya-mytya.png	6
38	Лента для мух	lenta-dlya-muh	Липкая лента от мух.	25.00	60	/static/uploads/products/038_lenta-dlya-muh.png	4
39	Горшок для цветов	gorshok-dlya-cvetov	Пластиковый горшок для цветов.	159.00	20	/static/uploads/products/039_gorshok-dlya-tsvetov.png	2
40	Клеёнка	kleyenka	Клеёнка для хозяйственных нужд.	299.00	12	/static/uploads/products/040_kleenka.png	6
41	Лампа светодиодная	lampa-svetodiodnaya	Светодиодная лампа для дома.	199.00	25	/static/uploads/products/041_lampa-svetodiodnaya.png	8
\.


--
-- Data for Name: product_image; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.product_image (id, product_id, image_url, sort_order, created_at) FROM stdin;
\.


--
-- Data for Name: product_review; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.product_review (id, product_id, user_id, rating, title, body, is_approved, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: promo_code; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.promo_code (id, code, description, discount_type, discount_value, min_order_amount, is_active, starts_at, ends_at, usage_limit, used_count, created_at) FROM stdin;
1	WELCOME10	Скидка 10% на заказ от 1000 ₽	percent	10.00	1000.00	t	\N	\N	\N	0	2026-04-11 23:11:14.628548
\.


--
-- Data for Name: user; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public."user" (id, username, email, password_hash, is_admin, role, full_name, phone, default_address) FROM stdin;
1	admin	\N	scrypt:32768:8:1$8MNHJHOS1HsWPFnT$f4968a2111d86f0bb1a159da9d9bb39d7aabc276189ec4a9ca170095e13685ee34300bb2d60d8dc693399ff81aa129cade2c01f5a03220b70d6d1eb43f05702e	t	admin	\N	\N	\N
\.


--
-- Name: callback_request_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.callback_request_id_seq', 1, false);


--
-- Name: category_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.category_id_seq', 8, true);


--
-- Name: favorite_item_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.favorite_item_id_seq', 1, false);


--
-- Name: news_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.news_id_seq', 1, false);


--
-- Name: notification_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.notification_id_seq', 1, false);


--
-- Name: order_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.order_id_seq', 1, false);


--
-- Name: order_item_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.order_item_id_seq', 1, false);


--
-- Name: order_status_history_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.order_status_history_id_seq', 1, false);


--
-- Name: product_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.product_id_seq', 41, true);


--
-- Name: product_image_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.product_image_id_seq', 1, false);


--
-- Name: product_review_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.product_review_id_seq', 1, false);


--
-- Name: promo_code_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.promo_code_id_seq', 1, true);


--
-- Name: user_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.user_id_seq', 1, true);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: callback_request callback_request_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.callback_request
    ADD CONSTRAINT callback_request_pkey PRIMARY KEY (id);


--
-- Name: category category_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category
    ADD CONSTRAINT category_pkey PRIMARY KEY (id);


--
-- Name: category category_slug_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.category
    ADD CONSTRAINT category_slug_key UNIQUE (slug);


--
-- Name: favorite_item favorite_item_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.favorite_item
    ADD CONSTRAINT favorite_item_pkey PRIMARY KEY (id);


--
-- Name: news news_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.news
    ADD CONSTRAINT news_pkey PRIMARY KEY (id);


--
-- Name: notification notification_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.notification
    ADD CONSTRAINT notification_pkey PRIMARY KEY (id);


--
-- Name: order_item order_item_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_item
    ADD CONSTRAINT order_item_pkey PRIMARY KEY (id);


--
-- Name: order order_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."order"
    ADD CONSTRAINT order_pkey PRIMARY KEY (id);


--
-- Name: order_status_history order_status_history_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_status_history
    ADD CONSTRAINT order_status_history_pkey PRIMARY KEY (id);


--
-- Name: product_image product_image_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_image
    ADD CONSTRAINT product_image_pkey PRIMARY KEY (id);


--
-- Name: product product_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product
    ADD CONSTRAINT product_pkey PRIMARY KEY (id);


--
-- Name: product_review product_review_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_review
    ADD CONSTRAINT product_review_pkey PRIMARY KEY (id);


--
-- Name: product product_slug_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product
    ADD CONSTRAINT product_slug_key UNIQUE (slug);


--
-- Name: promo_code promo_code_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.promo_code
    ADD CONSTRAINT promo_code_pkey PRIMARY KEY (id);


--
-- Name: favorite_item uq_favorite_item_user_product; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.favorite_item
    ADD CONSTRAINT uq_favorite_item_user_product UNIQUE (user_id, product_id);


--
-- Name: product_review uq_product_review_product_user; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_review
    ADD CONSTRAINT uq_product_review_product_user UNIQUE (product_id, user_id);


--
-- Name: user user_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_email_key UNIQUE (email);


--
-- Name: user user_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_pkey PRIMARY KEY (id);


--
-- Name: user user_username_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_username_key UNIQUE (username);


--
-- Name: ix_favorite_item_product_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_favorite_item_product_id ON public.favorite_item USING btree (product_id);


--
-- Name: ix_favorite_item_user_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_favorite_item_user_id ON public.favorite_item USING btree (user_id);


--
-- Name: ix_order_status_history_order_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_order_status_history_order_id ON public.order_status_history USING btree (order_id);


--
-- Name: ix_product_image_product_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_product_image_product_id ON public.product_image USING btree (product_id);


--
-- Name: ix_product_review_product_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_product_review_product_id ON public.product_review USING btree (product_id);


--
-- Name: ix_product_review_user_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_product_review_user_id ON public.product_review USING btree (user_id);


--
-- Name: ix_promo_code_code; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_promo_code_code ON public.promo_code USING btree (code);


--
-- Name: favorite_item favorite_item_product_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.favorite_item
    ADD CONSTRAINT favorite_item_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.product(id);


--
-- Name: favorite_item favorite_item_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.favorite_item
    ADD CONSTRAINT favorite_item_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);


--
-- Name: notification notification_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.notification
    ADD CONSTRAINT notification_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);


--
-- Name: order_item order_item_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_item
    ADD CONSTRAINT order_item_order_id_fkey FOREIGN KEY (order_id) REFERENCES public."order"(id);


--
-- Name: order_status_history order_status_history_changed_by_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_status_history
    ADD CONSTRAINT order_status_history_changed_by_user_id_fkey FOREIGN KEY (changed_by_user_id) REFERENCES public."user"(id);


--
-- Name: order_status_history order_status_history_order_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.order_status_history
    ADD CONSTRAINT order_status_history_order_id_fkey FOREIGN KEY (order_id) REFERENCES public."order"(id);


--
-- Name: order order_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."order"
    ADD CONSTRAINT order_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);


--
-- Name: product product_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product
    ADD CONSTRAINT product_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.category(id);


--
-- Name: product_image product_image_product_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_image
    ADD CONSTRAINT product_image_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.product(id);


--
-- Name: product_review product_review_product_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_review
    ADD CONSTRAINT product_review_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.product(id);


--
-- Name: product_review product_review_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.product_review
    ADD CONSTRAINT product_review_user_id_fkey FOREIGN KEY (user_id) REFERENCES public."user"(id);


--
-- PostgreSQL database dump complete
--

