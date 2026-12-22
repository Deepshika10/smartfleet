--
-- PostgreSQL database dump
--

\restrict qZMjtpDUx41aeUJepekt87vB2Uw9m2bgGKpHTXTx9YIEYOPKF3jLZkyUmDoW8bm

-- Dumped from database version 16.15 (Homebrew)
-- Dumped by pg_dump version 16.15 (Homebrew)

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

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: smartfleet_user
--

-- *not* creating schema, since initdb creates it


ALTER SCHEMA public OWNER TO smartfleet_user;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: components; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.components (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_type character varying NOT NULL,
    component_serial_number character varying,
    current_status character varying,
    installation_date timestamp without time zone,
    created_at timestamp without time zone
);


ALTER TABLE public.components OWNER TO smartfleet_user;

--
-- Name: components_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.components_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.components_id_seq OWNER TO smartfleet_user;

--
-- Name: components_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.components_id_seq OWNED BY public.components.id;


--
-- Name: cost_forecasts; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.cost_forecasts (
    id integer NOT NULL,
    run_id character varying NOT NULL,
    scenario character varying NOT NULL,
    horizons text,
    total_estimated_cost double precision NOT NULL,
    base_estimated_cost double precision NOT NULL,
    contingency_amount double precision NOT NULL,
    budget_30_day double precision,
    budget_60_day double precision,
    budget_90_day double precision,
    currency character varying,
    contingency_percent double precision,
    horizon_summaries text,
    events text,
    skipped text,
    assumptions text,
    limitations text,
    cost_assumptions text,
    created_at timestamp without time zone
);


ALTER TABLE public.cost_forecasts OWNER TO smartfleet_user;

--
-- Name: cost_forecasts_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.cost_forecasts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.cost_forecasts_id_seq OWNER TO smartfleet_user;

--
-- Name: cost_forecasts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.cost_forecasts_id_seq OWNED BY public.cost_forecasts.id;


--
-- Name: digital_twin_states; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.digital_twin_states (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    health_score double precision NOT NULL,
    degradation_rate double precision NOT NULL,
    current_temperature double precision,
    current_thickness double precision,
    current_braking_frequency double precision,
    current_mileage double precision,
    status character varying NOT NULL,
    last_updated timestamp without time zone
);


ALTER TABLE public.digital_twin_states OWNER TO smartfleet_user;

--
-- Name: digital_twin_states_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.digital_twin_states_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.digital_twin_states_id_seq OWNER TO smartfleet_user;

--
-- Name: digital_twin_states_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.digital_twin_states_id_seq OWNED BY public.digital_twin_states.id;


--
-- Name: failure_probability; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.failure_probability (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    predicted_rul double precision NOT NULL,
    uncertainty double precision NOT NULL,
    failure_probability double precision NOT NULL,
    risk_level character varying,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.failure_probability OWNER TO smartfleet_user;

--
-- Name: failure_probability_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.failure_probability_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.failure_probability_id_seq OWNER TO smartfleet_user;

--
-- Name: failure_probability_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.failure_probability_id_seq OWNED BY public.failure_probability.id;


--
-- Name: health_assessments; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.health_assessments (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    health_status character varying NOT NULL,
    urgency text NOT NULL,
    confidence character varying NOT NULL,
    predicted_rul double precision,
    uncertainty double precision,
    lower_bound double precision,
    upper_bound double precision,
    failure_probability double precision,
    risk_level character varying,
    digital_twin_health_score double precision,
    digital_twin_status character varying,
    most_influential_feature character varying,
    shap_explanation text,
    summary text NOT NULL,
    data_gaps text,
    conflict_flags text,
    created_at timestamp without time zone
);


ALTER TABLE public.health_assessments OWNER TO smartfleet_user;

--
-- Name: health_assessments_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.health_assessments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.health_assessments_id_seq OWNER TO smartfleet_user;

--
-- Name: health_assessments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.health_assessments_id_seq OWNED BY public.health_assessments.id;


--
-- Name: maintenance_recommendations; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.maintenance_recommendations (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    assessment_id integer,
    run_id character varying NOT NULL,
    health_status character varying,
    predicted_rul double precision,
    failure_probability double precision,
    uncertainty double precision,
    digital_twin_health_score double precision,
    digital_twin_status character varying,
    priority character varying NOT NULL,
    priority_rank integer NOT NULL,
    rank_position integer,
    recommended_action text NOT NULL,
    maintenance_window character varying NOT NULL,
    window_upper_days integer,
    reasoning text NOT NULL,
    evidence text,
    confidence character varying,
    data_gaps text,
    conflict_flags text,
    flags text,
    stale_assessment boolean NOT NULL,
    stale_reason character varying,
    freshness_seconds integer,
    disclaimer text,
    status character varying NOT NULL,
    status_updated_at timestamp without time zone,
    created_at timestamp without time zone
);


ALTER TABLE public.maintenance_recommendations OWNER TO smartfleet_user;

--
-- Name: maintenance_recommendations_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.maintenance_recommendations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.maintenance_recommendations_id_seq OWNER TO smartfleet_user;

--
-- Name: maintenance_recommendations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.maintenance_recommendations_id_seq OWNED BY public.maintenance_recommendations.id;


--
-- Name: notification_runs; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.notification_runs (
    id integer NOT NULL,
    run_id character varying NOT NULL,
    started_at timestamp without time zone NOT NULL,
    completed_at timestamp without time zone,
    filter_vehicle_id integer,
    filter_component_id integer,
    sources_evaluated text,
    notifications_created integer NOT NULL,
    duplicates_skipped integer NOT NULL,
    notifications_resolved integer NOT NULL,
    errors text,
    status character varying NOT NULL,
    created_at timestamp without time zone
);


ALTER TABLE public.notification_runs OWNER TO smartfleet_user;

--
-- Name: notification_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.notification_runs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.notification_runs_id_seq OWNER TO smartfleet_user;

--
-- Name: notification_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.notification_runs_id_seq OWNED BY public.notification_runs.id;


--
-- Name: notifications; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.notifications (
    id integer NOT NULL,
    notification_id character varying NOT NULL,
    run_id character varying,
    vehicle_id integer,
    component_id integer,
    related_entity_type character varying,
    related_entity_id character varying,
    category character varying NOT NULL,
    severity character varying NOT NULL,
    title character varying NOT NULL,
    message text NOT NULL,
    details text,
    source_module character varying,
    dedup_key character varying NOT NULL,
    status character varying NOT NULL,
    read_at timestamp without time zone,
    acknowledged_at timestamp without time zone,
    resolved_at timestamp without time zone,
    resolution_reason text,
    occurrence_count integer NOT NULL,
    last_seen timestamp without time zone,
    expires_at timestamp without time zone,
    notification_metadata text,
    created_at timestamp without time zone
);


ALTER TABLE public.notifications OWNER TO smartfleet_user;

--
-- Name: notifications_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.notifications_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.notifications_id_seq OWNER TO smartfleet_user;

--
-- Name: notifications_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.notifications_id_seq OWNED BY public.notifications.id;


--
-- Name: procurement_audit_events; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.procurement_audit_events (
    id integer NOT NULL,
    procurement_request_id integer NOT NULL,
    event_type character varying NOT NULL,
    old_status character varying,
    new_status character varying,
    reason text,
    actor character varying,
    created_at timestamp without time zone
);


ALTER TABLE public.procurement_audit_events OWNER TO smartfleet_user;

--
-- Name: procurement_audit_events_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.procurement_audit_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.procurement_audit_events_id_seq OWNER TO smartfleet_user;

--
-- Name: procurement_audit_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.procurement_audit_events_id_seq OWNED BY public.procurement_audit_events.id;


--
-- Name: procurement_requests; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.procurement_requests (
    id integer NOT NULL,
    request_id character varying NOT NULL,
    run_id character varying NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    maintenance_recommendation_id integer NOT NULL,
    vendor_recommendation_id integer,
    component_type character varying,
    maintenance_priority character varying,
    quantity integer NOT NULL,
    unit_price double precision NOT NULL,
    total_estimated_cost double precision NOT NULL,
    currency character varying NOT NULL,
    estimated_delivery_days integer,
    selected_vendor_id character varying,
    selected_vendor_name character varying,
    justification text NOT NULL,
    reasoning text NOT NULL,
    evidence text,
    stale_assessment boolean NOT NULL,
    stale_vendor_recommendation boolean NOT NULL,
    confidence character varying,
    status character varying NOT NULL,
    status_updated_at timestamp without time zone,
    approval_reason text,
    approved_by character varying,
    approved_at timestamp without time zone,
    rejection_reason text,
    cancelled_reason text,
    created_at timestamp without time zone
);


ALTER TABLE public.procurement_requests OWNER TO smartfleet_user;

--
-- Name: procurement_requests_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.procurement_requests_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.procurement_requests_id_seq OWNER TO smartfleet_user;

--
-- Name: procurement_requests_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.procurement_requests_id_seq OWNED BY public.procurement_requests.id;


--
-- Name: rul_predictions; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.rul_predictions (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    predicted_rul double precision NOT NULL,
    model_name character varying,
    prediction_timestamp timestamp without time zone
);


ALTER TABLE public.rul_predictions OWNER TO smartfleet_user;

--
-- Name: rul_predictions_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.rul_predictions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.rul_predictions_id_seq OWNER TO smartfleet_user;

--
-- Name: rul_predictions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.rul_predictions_id_seq OWNED BY public.rul_predictions.id;


--
-- Name: rul_uncertainty; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.rul_uncertainty (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    predicted_rul double precision NOT NULL,
    uncertainty double precision NOT NULL,
    lower_bound double precision NOT NULL,
    upper_bound double precision NOT NULL,
    prediction_timestamp timestamp without time zone,
    model_name character varying DEFAULT 'LSTM'::character varying,
    uncertainty_method character varying DEFAULT 'Monte Carlo Dropout'::character varying
);


ALTER TABLE public.rul_uncertainty OWNER TO smartfleet_user;

--
-- Name: rul_uncertainty_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.rul_uncertainty_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.rul_uncertainty_id_seq OWNER TO smartfleet_user;

--
-- Name: rul_uncertainty_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.rul_uncertainty_id_seq OWNED BY public.rul_uncertainty.id;


--
-- Name: sensor_reading; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.sensor_reading (
    id integer NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    "timestamp" timestamp without time zone,
    temperature double precision,
    thickness double precision,
    braking_frequency double precision,
    mileage double precision
);


ALTER TABLE public.sensor_reading OWNER TO smartfleet_user;

--
-- Name: sensor_reading_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.sensor_reading_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.sensor_reading_id_seq OWNER TO smartfleet_user;

--
-- Name: sensor_reading_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.sensor_reading_id_seq OWNED BY public.sensor_reading.id;


--
-- Name: vehicles; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.vehicles (
    id integer NOT NULL,
    vehicle_id character varying NOT NULL,
    vehicle_model character varying NOT NULL,
    manufacture_year integer,
    mileage double precision,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.vehicles OWNER TO smartfleet_user;

--
-- Name: vehicles_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.vehicles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.vehicles_id_seq OWNER TO smartfleet_user;

--
-- Name: vehicles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.vehicles_id_seq OWNED BY public.vehicles.id;


--
-- Name: vendor_recommendations; Type: TABLE; Schema: public; Owner: smartfleet_user
--

CREATE TABLE public.vendor_recommendations (
    id integer NOT NULL,
    run_id character varying NOT NULL,
    vehicle_id integer NOT NULL,
    component_id integer NOT NULL,
    recommendation_id integer,
    component_type character varying,
    maintenance_priority character varying,
    vendor_id character varying,
    vendor_name character varying,
    vendor_score double precision,
    rank_position integer,
    price double precision,
    stock_quantity integer,
    lead_time_days integer,
    rating double precision,
    warranty_months integer,
    score_breakdown text,
    ranked_vendors text,
    reasoning text NOT NULL,
    evidence text,
    stale_assessment boolean NOT NULL,
    confidence character varying,
    status character varying NOT NULL,
    created_at timestamp without time zone
);


ALTER TABLE public.vendor_recommendations OWNER TO smartfleet_user;

--
-- Name: vendor_recommendations_id_seq; Type: SEQUENCE; Schema: public; Owner: smartfleet_user
--

CREATE SEQUENCE public.vendor_recommendations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.vendor_recommendations_id_seq OWNER TO smartfleet_user;

--
-- Name: vendor_recommendations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: smartfleet_user
--

ALTER SEQUENCE public.vendor_recommendations_id_seq OWNED BY public.vendor_recommendations.id;


--
-- Name: components id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.components ALTER COLUMN id SET DEFAULT nextval('public.components_id_seq'::regclass);


--
-- Name: cost_forecasts id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.cost_forecasts ALTER COLUMN id SET DEFAULT nextval('public.cost_forecasts_id_seq'::regclass);


--
-- Name: digital_twin_states id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.digital_twin_states ALTER COLUMN id SET DEFAULT nextval('public.digital_twin_states_id_seq'::regclass);


--
-- Name: failure_probability id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.failure_probability ALTER COLUMN id SET DEFAULT nextval('public.failure_probability_id_seq'::regclass);


--
-- Name: health_assessments id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.health_assessments ALTER COLUMN id SET DEFAULT nextval('public.health_assessments_id_seq'::regclass);


--
-- Name: maintenance_recommendations id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.maintenance_recommendations ALTER COLUMN id SET DEFAULT nextval('public.maintenance_recommendations_id_seq'::regclass);


--
-- Name: notification_runs id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notification_runs ALTER COLUMN id SET DEFAULT nextval('public.notification_runs_id_seq'::regclass);


--
-- Name: notifications id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notifications ALTER COLUMN id SET DEFAULT nextval('public.notifications_id_seq'::regclass);


--
-- Name: procurement_audit_events id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_audit_events ALTER COLUMN id SET DEFAULT nextval('public.procurement_audit_events_id_seq'::regclass);


--
-- Name: procurement_requests id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests ALTER COLUMN id SET DEFAULT nextval('public.procurement_requests_id_seq'::regclass);


--
-- Name: rul_predictions id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_predictions ALTER COLUMN id SET DEFAULT nextval('public.rul_predictions_id_seq'::regclass);


--
-- Name: rul_uncertainty id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_uncertainty ALTER COLUMN id SET DEFAULT nextval('public.rul_uncertainty_id_seq'::regclass);


--
-- Name: sensor_reading id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.sensor_reading ALTER COLUMN id SET DEFAULT nextval('public.sensor_reading_id_seq'::regclass);


--
-- Name: vehicles id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vehicles ALTER COLUMN id SET DEFAULT nextval('public.vehicles_id_seq'::regclass);


--
-- Name: vendor_recommendations id; Type: DEFAULT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vendor_recommendations ALTER COLUMN id SET DEFAULT nextval('public.vendor_recommendations_id_seq'::regclass);


--
-- Data for Name: components; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.components (id, vehicle_id, component_type, component_serial_number, current_status, installation_date, created_at) FROM stdin;
1	1	Brake Pad	BRK-LIVE-FLEET-01	HEALTHY	2026-11-29 11:26:17.869593	2026-11-29 11:26:17.869596
2	2	Brake Pad	BRK-LIVE-FLEET-02	HEALTHY	2026-11-29 11:26:23.364417	2026-11-29 11:26:23.364419
3	3	Brake Pad	BRK-LIVE-FLEET-03	HEALTHY	2026-11-29 11:26:28.038977	2026-11-29 11:26:28.038978
4	4	Brake Pad	BRK-LIVE-FLEET-04	HEALTHY	2026-11-29 11:26:32.622004	2026-11-29 11:26:32.622006
5	1	Tire	LIVE-FLEET-01-TIR-01	HEALTHY	2026-12-14 08:04:32.311095	2026-12-14 08:04:32.311098
6	1	Engine Oil	LIVE-FLEET-01-OIL-01	HEALTHY	2026-12-14 08:04:32.313902	2026-12-14 08:04:32.313904
7	1	Battery	LIVE-FLEET-01-BAT-01	HEALTHY	2026-12-14 08:04:32.315141	2026-12-14 08:04:32.315142
8	2	Tire	LIVE-FLEET-02-TIR-01	HEALTHY	2026-12-14 08:04:32.316291	2026-12-14 08:04:32.316292
9	2	Engine Oil	LIVE-FLEET-02-OIL-01	HEALTHY	2026-12-14 08:04:32.317408	2026-12-14 08:04:32.317409
10	2	Battery	LIVE-FLEET-02-BAT-01	HEALTHY	2026-12-14 08:04:32.318494	2026-12-14 08:04:32.318496
11	3	Tire	LIVE-FLEET-03-TIR-01	HEALTHY	2026-12-14 08:04:32.319619	2026-12-14 08:04:32.31962
12	3	Engine Oil	LIVE-FLEET-03-OIL-01	HEALTHY	2026-12-14 08:04:32.320638	2026-12-14 08:04:32.320639
13	3	Battery	LIVE-FLEET-03-BAT-01	HEALTHY	2026-12-14 08:04:32.321639	2026-12-14 08:04:32.32164
14	4	Tire	LIVE-FLEET-04-TIR-01	HEALTHY	2026-12-14 08:04:32.322503	2026-12-14 08:04:32.322504
15	4	Engine Oil	LIVE-FLEET-04-OIL-01	HEALTHY	2026-12-14 08:04:32.323337	2026-12-14 08:04:32.323338
16	4	Battery	LIVE-FLEET-04-BAT-01	HEALTHY	2026-12-14 08:04:32.324323	2026-12-14 08:04:32.324324
\.


--
-- Data for Name: cost_forecasts; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.cost_forecasts (id, run_id, scenario, horizons, total_estimated_cost, base_estimated_cost, contingency_amount, budget_30_day, budget_60_day, budget_90_day, currency, contingency_percent, horizon_summaries, events, skipped, assumptions, limitations, cost_assumptions, created_at) FROM stdin;
1	aa68e99a07e7496d801b1070fb6ee582	expected	[30, 60, 90]	12250	12250	0	12250	12250	12250	USD	0.15	{"30": {"horizon_days": 30, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.19 days; failure probability 0.1157; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}, "60": {"horizon_days": 60, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.19 days; failure probability 0.1157; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}, "90": {"horizon_days": 90, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.19 days; failure probability 0.1157; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}}	[{"vehicle_id": 1, "vehicle_identifier": "LIVE-FLEET-01", "component_id": 1, "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "health_status": "GOOD", "predicted_rul_days": 32.19, "failure_probability": 0.1157, "risk_level": "LOW", "maintenance_priority": "LOW", "maintenance_window": "NEXT_SERVICE", "forecast_event": "inspection", "estimated_cost": 250.0, "expected_within_days": 30, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health GOOD; RUL 32.19 days; failure probability 0.1157; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0.", "stale_assessment": false, "confidence": "HIGH", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 2, "vehicle_identifier": "LIVE-FLEET-02", "component_id": 2, "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 23.78, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0.", "stale_assessment": false, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 3, "vehicle_identifier": "LIVE-FLEET-03", "component_id": 3, "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 13.73, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0.", "stale_assessment": false, "confidence": "HIGH", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 4, "vehicle_identifier": "LIVE-FLEET-04", "component_id": 4, "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 7.99, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE Forecast event: replacement. Estimated cost: 4000.0.", "stale_assessment": false, "confidence": "HIGH", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}]	[]	["Scenario: expected (optimistic=minimum, expected=all actionable, conservative=expected+verification inspections+contingency).", "Currency: USD.", "Contingency percent (conservative only): 0.15.", "Event timing = min(predicted RUL, maintenance window upper days), capped at 90 days.", "Replacement cost = part + labor + additional service; inspection = inspection cost."]	["Costs use unverified prototype placeholder assumptions, not vendor quotes.", "Only registered component types with cost assumptions are forecasted.", "Timing uses min(predicted RUL, maintenance window) as a heuristic.", "Scenarios are deterministic rule-based allowances, not statistical intervals.", "Forecasts depend on the latest scheduling recommendation per component."]	{"currency": "USD", "contingency_percent": 0.15, "components": {"Brake Pad": {"replacement_part_cost": 3500, "labor_cost": 500, "inspection_cost": 250, "additional_service_cost": 0.0, "notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use."}}, "default_component": {"replacement_part_cost": 0.0, "labor_cost": 0.0, "inspection_cost": 0.0, "additional_service_cost": 0.0, "notes": "Prototype placeholder for unconfigured component types."}}	2026-11-29 11:35:32.675644
2	68081359451145afb31a85477c202a4c	expected	[30, 60, 90]	12250	12250	0	12250	12250	12250	USD	0.15	{"30": {"horizon_days": 30, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}, "60": {"horizon_days": 60, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}, "90": {"horizon_days": 90, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0."}]}}	[{"vehicle_id": 1, "vehicle_identifier": "LIVE-FLEET-01", "component_id": 1, "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "health_status": "GOOD", "predicted_rul_days": 32.37, "failure_probability": 0.1085, "risk_level": "LOW", "maintenance_priority": "LOW", "maintenance_window": "NEXT_SERVICE", "forecast_event": "inspection", "estimated_cost": 250.0, "expected_within_days": 30, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE Forecast event: inspection. Estimated cost: 250.0.", "stale_assessment": false, "confidence": "HIGH", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 2, "vehicle_identifier": "LIVE-FLEET-02", "component_id": 2, "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 23.78, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 3, "vehicle_identifier": "LIVE-FLEET-03", "component_id": 3, "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 13.73, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 4, "vehicle_identifier": "LIVE-FLEET-04", "component_id": 4, "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 7.99, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}]	[]	["Scenario: expected (optimistic=minimum, expected=all actionable, conservative=expected+verification inspections+contingency).", "Currency: USD.", "Contingency percent (conservative only): 0.15.", "Event timing = min(predicted RUL, maintenance window upper days), capped at 90 days.", "Replacement cost = part + labor + additional service; inspection = inspection cost."]	["Costs use unverified prototype placeholder assumptions, not vendor quotes.", "Only registered component types with cost assumptions are forecasted.", "Timing uses min(predicted RUL, maintenance window) as a heuristic.", "Scenarios are deterministic rule-based allowances, not statistical intervals.", "Forecasts depend on the latest scheduling recommendation per component."]	{"currency": "USD", "contingency_percent": 0.15, "components": {"Brake Pad": {"replacement_part_cost": 3500, "labor_cost": 500, "inspection_cost": 250, "additional_service_cost": 0.0, "notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use."}}, "default_component": {"replacement_part_cost": 0.0, "labor_cost": 0.0, "inspection_cost": 0.0, "additional_service_cost": 0.0, "notes": "Prototype placeholder for unconfigured component types."}}	2026-11-29 11:52:46.68856
3	558853bb4ec543cd83596d685e4fcfaf	expected	[30, 60, 90]	12250	12250	0	12250	12250	12250	USD	0.15	{"30": {"horizon_days": 30, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}, "60": {"horizon_days": 60, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}, "90": {"horizon_days": 90, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}}	[{"vehicle_id": 1, "vehicle_identifier": "LIVE-FLEET-01", "component_id": 1, "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "health_status": "GOOD", "predicted_rul_days": 32.37, "failure_probability": 0.1085, "risk_level": "LOW", "maintenance_priority": "LOW", "maintenance_window": "NEXT_SERVICE", "forecast_event": "inspection", "estimated_cost": 250.0, "expected_within_days": 30, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 2, "vehicle_identifier": "LIVE-FLEET-02", "component_id": 2, "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 23.78, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 3, "vehicle_identifier": "LIVE-FLEET-03", "component_id": 3, "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 13.73, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 4, "vehicle_identifier": "LIVE-FLEET-04", "component_id": 4, "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 7.99, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "CANCELLED", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}]	[]	["Scenario: expected (optimistic=minimum, expected=all actionable, conservative=expected+verification inspections+contingency).", "Currency: USD.", "Contingency percent (conservative only): 0.15.", "Event timing = min(predicted RUL, maintenance window upper days), capped at 90 days.", "Replacement cost = part + labor + additional service; inspection = inspection cost."]	["Costs use unverified prototype placeholder assumptions, not vendor quotes.", "Only registered component types with cost assumptions are forecasted.", "Timing uses min(predicted RUL, maintenance window) as a heuristic.", "Scenarios are deterministic rule-based allowances, not statistical intervals.", "Forecasts depend on the latest scheduling recommendation per component."]	{"currency": "USD", "contingency_percent": 0.15, "components": {"Brake Pad": {"replacement_part_cost": 3500, "labor_cost": 500, "inspection_cost": 250, "additional_service_cost": 0.0, "notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use."}}, "default_component": {"replacement_part_cost": 0.0, "labor_cost": 0.0, "inspection_cost": 0.0, "additional_service_cost": 0.0, "notes": "Prototype placeholder for unconfigured component types."}}	2026-11-29 12:18:31.802353
4	e360d37a7a1543ec9fcd876168a8c520	expected	[30, 60, 90]	12250	12250	0	12250	12250	12250	USD	0.15	{"30": {"horizon_days": 30, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}, "60": {"horizon_days": 60, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}, "90": {"horizon_days": 90, "total_estimated_cost": 12250.0, "expected_inspections": 1, "expected_replacements": 3, "vehicles_affected": 4, "cost_by_component_type": {"Brake Pad": 12250.0}, "cost_by_priority": {"LOW": 250.0, "URGENT": 12000.0}, "top_contributors": [{"vehicle_identifier": "LIVE-FLEET-02", "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-03", "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-04", "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "maintenance_priority": "URGENT", "forecast_event": "replacement", "estimated_cost": 4000.0, "reason": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting."}, {"vehicle_identifier": "LIVE-FLEET-01", "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "maintenance_priority": "LOW", "forecast_event": "inspection", "estimated_cost": 250.0, "reason": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting."}]}}	[{"vehicle_id": 1, "vehicle_identifier": "LIVE-FLEET-01", "component_id": 1, "component_serial_number": "BRK-LIVE-FLEET-01", "component_type": "Brake Pad", "health_status": "GOOD", "predicted_rul_days": 32.37, "failure_probability": 0.1085, "risk_level": "LOW", "maintenance_priority": "LOW", "maintenance_window": "NEXT_SERVICE", "forecast_event": "inspection", "estimated_cost": 250.0, "expected_within_days": 30, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health GOOD; RUL 32.37 days; failure probability 0.1085; risk LOW; window NEXT_SERVICE; stale assessment: refresh before acting Forecast event: inspection. Estimated cost: 250.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 2, "vehicle_identifier": "LIVE-FLEET-02", "component_id": 2, "component_serial_number": "BRK-LIVE-FLEET-02", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 23.78, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 23.78 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 3, "vehicle_identifier": "LIVE-FLEET-03", "component_id": 3, "component_serial_number": "BRK-LIVE-FLEET-03", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 13.73, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 13.73 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}, {"vehicle_id": 4, "vehicle_identifier": "LIVE-FLEET-04", "component_id": 4, "component_serial_number": "BRK-LIVE-FLEET-04", "component_type": "Brake Pad", "health_status": "CRITICAL", "predicted_rul_days": 7.99, "failure_probability": 1.0, "risk_level": "CRITICAL", "maintenance_priority": "URGENT", "maintenance_window": "IMMEDIATE", "forecast_event": "replacement", "estimated_cost": 4000.0, "expected_within_days": 1, "horizons": [30, 60, 90], "beyond_horizon": false, "reasoning": "health CRITICAL; RUL 7.99 days; failure probability 1.0000; risk CRITICAL; window IMMEDIATE; stale assessment: refresh before acting Forecast event: replacement. Estimated cost: 4000.0. Underlying assessment is stale; refresh before acting.", "stale_assessment": true, "confidence": "MEDIUM", "recommendation_status": "PENDING", "cost_assumption_notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use.", "currency": "USD"}]	[]	["Scenario: expected (optimistic=minimum, expected=all actionable, conservative=expected+verification inspections+contingency).", "Currency: USD.", "Contingency percent (conservative only): 0.15.", "Event timing = min(predicted RUL, maintenance window upper days), capped at 90 days.", "Replacement cost = part + labor + additional service; inspection = inspection cost."]	["Costs use unverified prototype placeholder assumptions, not vendor quotes.", "Only registered component types with cost assumptions are forecasted.", "Timing uses min(predicted RUL, maintenance window) as a heuristic.", "Scenarios are deterministic rule-based allowances, not statistical intervals.", "Forecasts depend on the latest scheduling recommendation per component."]	{"currency": "USD", "contingency_percent": 0.15, "components": {"Brake Pad": {"replacement_part_cost": 3500, "labor_cost": 500, "inspection_cost": 250, "additional_service_cost": 0.0, "notes": "Prototype placeholder only. Replace with verified vendor quotes before operational use."}}, "default_component": {"replacement_part_cost": 0.0, "labor_cost": 0.0, "inspection_cost": 0.0, "additional_service_cost": 0.0, "notes": "Prototype placeholder for unconfigured component types."}}	2026-11-30 06:02:50.312988
\.


--
-- Data for Name: digital_twin_states; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.digital_twin_states (id, vehicle_id, component_id, health_score, degradation_rate, current_temperature, current_thickness, current_braking_frequency, current_mileage, status, last_updated) FROM stdin;
1	1	1	94.15	0.0076	70.4	9.33	10	15057.82	HEALTHY	2026-11-29 11:26:17.976641
2	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:26:23.462417
3	3	3	48.01	0.0062	98.66	5.76	26	52163.88	WARNING	2026-11-29 11:26:28.140255
4	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:26:32.72493
5	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:22.688333
6	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:23.95819
7	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:24.79642
8	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:26.141553
9	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:27.226882
10	4	4	30.11	0.0063	110.33	4.18	31	68219.27	CRITICAL	2026-11-29 11:34:29.938447
11	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:46:33.239552
12	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:45.436903
13	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:46.846569
14	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:47.982111
15	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:49.114364
16	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:53.361989
17	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:51:59.355692
18	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:52:03.581762
19	1	1	92.53	0	72.5	9.3	12	24505	HEALTHY	2026-11-29 11:52:08.313403
20	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:16.877973
21	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:22.939637
22	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:25.829226
23	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:28.297344
24	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:29.721017
25	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:30.868777
26	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:32.140579
27	2	2	79.34	0.0023	64.84	7.59	8	30093.64	HEALTHY	2026-11-29 11:52:32.82513
28	3	3	51.42	0.0045	89.76	5.6	24	52206.67	WARNING	2026-11-29 12:17:21.502984
29	1	1	91.9	0.0025	74.34	9.19	8	24537.22	HEALTHY	2026-11-29 12:51:30.273729
30	1	1	92.29	0.0021	69.15	9.1	7	24559.8	HEALTHY	2026-11-30 06:00:33.139235
\.


--
-- Data for Name: failure_probability; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.failure_probability (id, vehicle_id, component_id, predicted_rul, uncertainty, failure_probability, risk_level, created_at) FROM stdin;
1	1	1	32.19	1.83	0.1157	LOW	2026-11-29 11:26:22.446305
2	2	2	23.78	1.14	1	CRITICAL	2026-11-29 11:26:27.926389
3	3	3	13.73	0.53	1	CRITICAL	2026-11-29 11:26:32.511951
4	4	4	7.99	0.32	1	CRITICAL	2026-11-29 11:26:37.079682
5	1	1	32.58	2.08	0.1074	LOW	2026-11-29 11:34:39.213106
6	1	1	32.37	1.92	0.1085	LOW	2026-11-29 11:46:54.486972
7	3	3	12.85	0.44	1	CRITICAL	2026-11-29 12:17:56.907245
8	1	1	31.61	1.59	0.1556	LOW	2026-11-30 05:38:48.650162
9	1	1	30.85	1.85	0.323	LOW	2026-11-30 06:00:48.869196
10	1	1	31.35	1.88	0.2364	LOW	2026-11-30 06:16:26.260437
\.


--
-- Data for Name: health_assessments; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.health_assessments (id, vehicle_id, component_id, health_status, urgency, confidence, predicted_rul, uncertainty, lower_bound, upper_bound, failure_probability, risk_level, digital_twin_health_score, digital_twin_status, most_influential_feature, shap_explanation, summary, data_gaps, conflict_flags, created_at) FROM stdin;
1	1	1	GOOD	Schedule inspection at the next service.	HIGH	32.19	1.83	28.6	35.79	0.1157	LOW	94.15	HEALTHY	thickness	{"temperature": -1.1955561898648739, "thickness": 32.38731260597706, "braking_frequency": -0.037659620167687535, "mileage": 0.13709426764398813}	Brake pad condition: GOOD. Predicted remaining useful life: 32.19 days. Estimated probability of RUL falling within the 30-day horizon: 11.57%. Primary contributing factor: thickness. Recommended action: Schedule inspection at the next service.	[]	[]	2026-11-29 11:26:23.352196
2	2	2	CRITICAL	Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	HIGH	23.78	1.14	21.54	26.02	1	CRITICAL	79.34	HEALTHY	thickness	{"temperature": -1.8859383165836334, "thickness": 26.138741239905357, "braking_frequency": -0.5731208245269954, "mileage": -0.1317433612421155}	Brake pad condition: CRITICAL. Predicted remaining useful life: 23.78 days. Estimated probability of RUL falling within the 30-day horizon: 100.0%. Primary contributing factor: thickness. Recommended action: Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	2026-11-29 11:26:28.028887
3	3	3	CRITICAL	Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	HIGH	13.73	0.53	12.7	14.77	1	CRITICAL	48.01	WARNING	thickness	{"temperature": -1.8306372044607997, "thickness": 14.794415980577469, "braking_frequency": 0.05298236943781376, "mileage": 0.19635458463744726}	Brake pad condition: CRITICAL. Predicted remaining useful life: 13.73 days. Estimated probability of RUL falling within the 30-day horizon: 100.0%. Primary contributing factor: thickness. Recommended action: Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	[]	[]	2026-11-29 11:26:32.611893
4	4	4	CRITICAL	Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	HIGH	7.99	0.32	7.37	8.62	1	CRITICAL	30.11	CRITICAL	thickness	{"temperature": -0.94339878577739, "thickness": 7.015539456391707, "braking_frequency": 1.228444377426058, "mileage": 0.16802881751209497}	Brake pad condition: CRITICAL. Predicted remaining useful life: 7.99 days. Estimated probability of RUL falling within the 30-day horizon: 100.0%. Primary contributing factor: thickness. Recommended action: Immediate inspection is recommended. Restrict vehicle operation until the component is assessed by qualified personnel.	[]	[]	2026-11-29 11:26:37.182395
5	1	1	GOOD	Schedule inspection at the next service.	HIGH	32.37	1.92	28.61	36.14	0.1085	LOW	92.53	HEALTHY	thickness	{"temperature": -1.1315737273544073, "thickness": 32.72383100539446, "braking_frequency": -0.05286922096274793, "mileage": 0.10911330790258944}	Brake pad condition: GOOD. Predicted remaining useful life: 32.37 days. Estimated probability of RUL falling within the 30-day horizon: 10.85%. Primary contributing factor: thickness. Recommended action: Schedule inspection at the next service.	[]	[]	2026-11-29 11:47:02.963533
6	1	1	GOOD	Schedule inspection at the next service.	HIGH	32.37	1.92	28.61	36.14	0.1085	LOW	92.53	HEALTHY	thickness	{"temperature": -1.2489662393927574, "thickness": 33.93883644789457, "braking_frequency": -0.03373146615922451, "mileage": 0.10825819987803698}	Brake pad condition: GOOD. Predicted remaining useful life: 32.37 days. Estimated probability of RUL falling within the 30-day horizon: 10.85%. Primary contributing factor: thickness. Recommended action: Schedule inspection at the next service.	[]	[]	2026-11-29 12:05:59.80049
\.


--
-- Data for Name: maintenance_recommendations; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.maintenance_recommendations (id, vehicle_id, component_id, assessment_id, run_id, health_status, predicted_rul, failure_probability, uncertainty, digital_twin_health_score, digital_twin_status, priority, priority_rank, rank_position, recommended_action, maintenance_window, window_upper_days, reasoning, evidence, confidence, data_gaps, conflict_flags, flags, stale_assessment, stale_reason, freshness_seconds, disclaimer, status, status_updated_at, created_at) FROM stdin;
1	4	4	4	9d4f9e89dc014052aeaf223d2dbd5b80	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=HIGH; digital_twin=CRITICAL score=30.11. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=HIGH", "digital_twin=CRITICAL score=30.11"]	HIGH	[]	[]	[]	f	\N	23	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:27:00.2361
2	3	3	3	9d4f9e89dc014052aeaf223d2dbd5b80	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=HIGH; digital_twin=WARNING score=48.01. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=HIGH", "digital_twin=WARNING score=48.01"]	HIGH	[]	[]	[]	f	\N	27	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:27:00.2361
3	2	2	2	9d4f9e89dc014052aeaf223d2dbd5b80	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk. Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	[]	f	\N	32	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:27:00.2361
4	1	1	1	9d4f9e89dc014052aeaf223d2dbd5b80	GOOD	32.19	0.1157	1.83	94.15	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1157 risk_level=LOW; predicted_rul_days=32.19 (interval 28.60-35.79); uncertainty_days=1.83 confidence=HIGH; digital_twin=HEALTHY score=94.15. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=GOOD", "failure_probability=0.1157 risk_level=LOW", "predicted_rul_days=32.19 (interval 28.60-35.79)", "uncertainty_days=1.83 confidence=HIGH", "digital_twin=HEALTHY score=94.15"]	HIGH	[]	[]	[]	f	\N	36	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:27:00.2361
5	4	4	4	79290666711d45ba995bb01e93ea965d	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=HIGH; digital_twin=CRITICAL score=30.11. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=HIGH", "digital_twin=CRITICAL score=30.11"]	HIGH	[]	[]	[]	f	\N	495	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:34:52.869992
6	3	3	3	79290666711d45ba995bb01e93ea965d	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=HIGH; digital_twin=WARNING score=48.01. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=HIGH", "digital_twin=WARNING score=48.01"]	HIGH	[]	[]	[]	f	\N	500	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:34:52.869992
7	2	2	2	79290666711d45ba995bb01e93ea965d	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk. Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	[]	f	\N	504	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:34:52.869992
8	1	1	1	79290666711d45ba995bb01e93ea965d	GOOD	32.19	0.1157	1.83	94.15	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1157 risk_level=LOW; predicted_rul_days=32.19 (interval 28.60-35.79); uncertainty_days=1.83 confidence=HIGH; digital_twin=HEALTHY score=94.15. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=GOOD", "failure_probability=0.1157 risk_level=LOW", "predicted_rul_days=32.19 (interval 28.60-35.79)", "uncertainty_days=1.83 confidence=HIGH", "digital_twin=HEALTHY score=94.15"]	HIGH	[]	[]	[]	f	\N	509	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:34:52.869992
9	4	4	4	56c8540946d54555864e33d565ee53c9	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 1231s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 1231s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	1231	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:47:08.858554
10	3	3	3	56c8540946d54555864e33d565ee53c9	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded (age 1236s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded (age 1236s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	1236	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:47:08.858554
11	2	2	2	56c8540946d54555864e33d565ee53c9	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 1240s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 1240s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	1240	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:47:08.858554
12	1	1	5	56c8540946d54555864e33d565ee53c9	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=HIGH; digital_twin=HEALTHY score=92.53. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=HIGH", "digital_twin=HEALTHY score=92.53"]	HIGH	[]	[]	[]	f	\N	5	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:47:08.858554
13	4	4	4	fbd6b4e4d2f8448c8ce1e20e670c6ba2	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 1561s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 1561s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	1561	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:52:38.995747
14	3	3	3	fbd6b4e4d2f8448c8ce1e20e670c6ba2	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded (age 1566s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded (age 1566s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	1566	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:52:38.995747
15	2	2	2	fbd6b4e4d2f8448c8ce1e20e670c6ba2	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 1570s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 1570s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	1570	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:52:38.995747
16	1	1	5	fbd6b4e4d2f8448c8ce1e20e670c6ba2	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=HIGH; digital_twin=HEALTHY score=92.53. Confidence: HIGH. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=HIGH", "digital_twin=HEALTHY score=92.53"]	HIGH	[]	[]	[]	f	\N	336	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 11:52:38.995747
17	4	4	4	7af5d4d57db14cf995db8587b991905e	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 2974s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 2974s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	2974	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:16:12.079805
18	3	3	3	7af5d4d57db14cf995db8587b991905e	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded (age 2979s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded (age 2979s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	2979	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:16:12.079805
19	2	2	2	7af5d4d57db14cf995db8587b991905e	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 2984s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 2984s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	2984	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:16:12.079805
20	1	1	6	7af5d4d57db14cf995db8587b991905e	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=MEDIUM; digital_twin=HEALTHY score=92.53; staleness:age_exceeded+newer_data_beyond_grace (age 612s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=MEDIUM", "digital_twin=HEALTHY score=92.53", "staleness:age_exceeded+newer_data_beyond_grace (age 612s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	612	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:16:12.079805
22	3	3	3	c5a4aa485faa48c493b9091f06ba6002	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded+newer_data_beyond_grace (age 3101s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded+newer_data_beyond_grace (age 3101s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	3101	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:13.6818
23	2	2	2	c5a4aa485faa48c493b9091f06ba6002	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 3105s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 3105s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	3105	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:13.6818
24	1	1	6	c5a4aa485faa48c493b9091f06ba6002	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=MEDIUM; digital_twin=HEALTHY score=92.53; staleness:age_exceeded+newer_data_beyond_grace (age 733s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=MEDIUM", "digital_twin=HEALTHY score=92.53", "staleness:age_exceeded+newer_data_beyond_grace (age 733s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	733	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:13.6818
21	4	4	4	c5a4aa485faa48c493b9091f06ba6002	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 3096s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 3096s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	3096	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	CANCELLED	2026-11-29 12:18:26.158244	2026-11-29 12:18:13.6818
25	4	4	4	55bdfb4886774e9fa242d7173e65eec8	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 3139s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 3139s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	3139	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:56.507429
26	3	3	3	55bdfb4886774e9fa242d7173e65eec8	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded+newer_data_beyond_grace (age 3143s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded+newer_data_beyond_grace (age 3143s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	3143	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:56.507429
27	2	2	2	55bdfb4886774e9fa242d7173e65eec8	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 3148s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 3148s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	3148	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:56.507429
28	1	1	6	55bdfb4886774e9fa242d7173e65eec8	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=MEDIUM; digital_twin=HEALTHY score=92.53; staleness:age_exceeded+newer_data_beyond_grace (age 776s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=MEDIUM", "digital_twin=HEALTHY score=92.53", "staleness:age_exceeded+newer_data_beyond_grace (age 776s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	776	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-29 12:18:56.507429
29	4	4	4	b559a1ae2495485a8a705ce1112212c4	CRITICAL	7.99	1	0.32	30.11	CRITICAL	URGENT	0	1	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=7.99 (interval 7.37-8.62); uncertainty_days=0.32 confidence=MEDIUM; digital_twin=CRITICAL score=30.11; staleness:age_exceeded (age 66942s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=7.99 (interval 7.37-8.62)", "uncertainty_days=0.32 confidence=MEDIUM", "digital_twin=CRITICAL score=30.11", "staleness:age_exceeded (age 66942s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded	66942	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-30 06:02:19.450904
30	3	3	3	b559a1ae2495485a8a705ce1112212c4	CRITICAL	13.73	1	0.53	48.01	WARNING	URGENT	0	2	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=13.73 (interval 12.70-14.77); uncertainty_days=0.53 confidence=MEDIUM; digital_twin=WARNING score=48.01; staleness:age_exceeded+newer_data_beyond_grace (age 66946s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=13.73 (interval 12.70-14.77)", "uncertainty_days=0.53 confidence=MEDIUM", "digital_twin=WARNING score=48.01", "staleness:age_exceeded+newer_data_beyond_grace (age 66946s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	66946	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-30 06:02:19.450904
31	2	2	2	b559a1ae2495485a8a705ce1112212c4	CRITICAL	23.78	1	1.14	79.34	HEALTHY	URGENT	0	3	Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician.	IMMEDIATE	1	Priority URGENT: Urgent inspection recommended. Restrict vehicle operation pending inspection by qualified personnel. Replacement should be determined by a qualified technician. Evidence: health_status=CRITICAL; failure_probability=1.0000 risk_level=CRITICAL; predicted_rul_days=23.78 (interval 21.54-26.02); uncertainty_days=1.14 confidence=MEDIUM; digital_twin=HEALTHY score=79.34; conflict:twin_probability_mismatch:healthy_twin_critical_risk; staleness:age_exceeded (age 66951s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=CRITICAL", "failure_probability=1.0000 risk_level=CRITICAL", "predicted_rul_days=23.78 (interval 21.54-26.02)", "uncertainty_days=1.14 confidence=MEDIUM", "digital_twin=HEALTHY score=79.34", "conflict:twin_probability_mismatch:healthy_twin_critical_risk", "staleness:age_exceeded (age 66951s)"]	MEDIUM	[]	["twin_probability_mismatch:healthy_twin_critical_risk"]	["stale_assessment"]	t	age_exceeded	66951	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-30 06:02:19.450904
32	1	1	6	b559a1ae2495485a8a705ce1112212c4	GOOD	32.37	0.1085	1.92	92.53	HEALTHY	LOW	3	4	Inspect at the next scheduled service.	NEXT_SERVICE	30	Priority LOW: Inspect at the next scheduled service. Evidence: health_status=GOOD; failure_probability=0.1085 risk_level=LOW; predicted_rul_days=32.37 (interval 28.61-36.14); uncertainty_days=1.92 confidence=MEDIUM; digital_twin=HEALTHY score=92.53; staleness:age_exceeded+newer_data_beyond_grace (age 64579s). Confidence: MEDIUM. Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications. Data-quality note: the underlying health assessment is stale (age_exceeded+newer_data_beyond_grace); refresh it by re-running POST /health-assessment before acting on this recommendation.	["health_status=GOOD", "failure_probability=0.1085 risk_level=LOW", "predicted_rul_days=32.37 (interval 28.61-36.14)", "uncertainty_days=1.92 confidence=MEDIUM", "digital_twin=HEALTHY score=92.53", "staleness:age_exceeded+newer_data_beyond_grace (age 64579s)"]	MEDIUM	[]	[]	["stale_assessment"]	t	age_exceeded+newer_data_beyond_grace	64579	Decision support only for simulated prototype data; confirm component condition with a qualified technician and manufacturer specifications.	PENDING	\N	2026-11-30 06:02:19.450904
\.


--
-- Data for Name: notification_runs; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.notification_runs (id, run_id, started_at, completed_at, filter_vehicle_id, filter_component_id, sources_evaluated, notifications_created, duplicates_skipped, notifications_resolved, errors, status, created_at) FROM stdin;
1	9d22630f8c8a4b23b14e4bf57f3267de	2026-11-29 11:35:56.715124	2026-11-29 11:35:56.778602	\N	\N	["cost", "data", "health", "maintenance", "procurement", "vendor"]	10	0	0	[]	COMPLETED	2026-11-29 11:35:56.715124
2	e6a573899d474ed18fd7bb6c45a7d29e	2026-11-29 11:53:24.709003	2026-11-29 11:53:24.787201	\N	\N	["cost", "data", "health", "maintenance", "procurement", "vendor"]	16	10	0	[]	COMPLETED	2026-11-29 11:53:24.709003
3	a986c4bacf0741378a858cb2498a4238	2026-11-29 11:53:27.988041	2026-11-29 11:53:28.037463	\N	\N	["cost", "data", "health", "maintenance", "procurement", "vendor"]	0	26	0	[]	COMPLETED	2026-11-29 11:53:27.988041
4	54eb7f763a2a465ea6576de82ecf0845	2026-11-29 11:53:53.540849	2026-11-29 11:53:53.59574	\N	\N	["cost", "data", "health", "maintenance", "procurement", "vendor"]	2	24	0	[]	COMPLETED	2026-11-29 11:53:53.540849
\.


--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.notifications (id, notification_id, run_id, vehicle_id, component_id, related_entity_type, related_entity_id, category, severity, title, message, details, source_module, dedup_key, status, read_at, acknowledged_at, resolved_at, resolution_reason, occurrence_count, last_seen, expires_at, notification_metadata, created_at) FROM stdin;
1	NTF-BF46A99DE651	9d22630f8c8a4b23b14e4bf57f3267de	1	1	sensor_reading	30	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 427s old.	{"age_seconds": 427}	telemetry	DATA:1:1:stale_telemetry	RESOLVED	\N	\N	2026-11-29 11:53:44.850639	dismissed	3	2026-11-29 11:53:27.988041	\N	{}	2026-11-29 11:35:56.715124
3	NTF-24EB4667ACDF	9d22630f8c8a4b23b14e4bf57f3267de	2	2	sensor_reading	60	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 1624s old.	{"age_seconds": 1624}	telemetry	DATA:2:2:stale_telemetry	RESOLVED	\N	\N	2026-11-29 11:53:48.536539	dismissed	3	2026-11-29 11:53:27.988041	\N	{}	2026-11-29 11:35:56.715124
2	NTF-5C1AD385355B	9d22630f8c8a4b23b14e4bf57f3267de	2	2	health_assessment	2	HEALTH	CRITICAL	Health risk: Brake Pad on LIVE-FLEET-02	Health status CRITICAL, failure probability 1.0, RUL 23.78 days.	{"health_status": "CRITICAL", "failure_probability": 1.0, "predicted_rul": 23.78, "confidence": "HIGH", "conflicts": ["twin_probability_mismatch:healthy_twin_critical_risk"], "data_gaps": []}	health_assessment	HEALTH:2:2:health_risk	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
11	NTF-8011A20905DA	e6a573899d474ed18fd7bb6c45a7d29e	1	1	procurement_request	PR-B5DFF19261BB	PROCUREMENT	MEDIUM	Procurement PENDING_APPROVAL: Brake Pad	Procurement request PR-B5DFF19261BB is PENDING_APPROVAL.	{"request_id": "PR-B5DFF19261BB", "status": "PENDING_APPROVAL", "stale_assessment": false, "stale_vendor_recommendation": false}	procurement	PROCUREMENT:1:1:procurement_pending_approval	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
16	NTF-B15E12810F55	e6a573899d474ed18fd7bb6c45a7d29e	2	2	procurement_request	PR-B4C407B336AD	PROCUREMENT	MEDIUM	Stale procurement data: Brake Pad	Procurement request uses stale assessment/vendor data.	{"request_id": "PR-B4C407B336AD"}	procurement	PROCUREMENT:2:2:procurement_stale_data	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
12	NTF-56F3084B7740	e6a573899d474ed18fd7bb6c45a7d29e	2	2	health_assessment	2	DATA	MEDIUM	Stale health assessment: Brake Pad	Health assessment is stale; refresh before acting.	{"assessment_id": 2, "created_at": "2026-11-29T11:26:28.028887"}	health_assessment	DATA:2:2:stale_assessment	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
4	NTF-865775379C3E	9d22630f8c8a4b23b14e4bf57f3267de	2	2	maintenance_recommendation	7	MAINTENANCE	CRITICAL	Maintenance action required: Brake Pad	Priority URGENT; RUL 23.78 days; failure probability 1.0.	{"priority": "URGENT", "health_status": "CRITICAL", "predicted_rul": 23.78, "failure_probability": 1.0, "maintenance_window": "IMMEDIATE"}	maintenance_scheduling	MAINTENANCE:2:2:action_required	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
13	NTF-A99DFF216FAE	e6a573899d474ed18fd7bb6c45a7d29e	2	2	maintenance_recommendation	15	MAINTENANCE	MEDIUM	Stale maintenance recommendation: Brake Pad	Maintenance recommendation is based on stale assessment.	{"stale_reason": "age_exceeded"}	maintenance_scheduling	MAINTENANCE:2:2:stale_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
14	NTF-9B10066D827B	e6a573899d474ed18fd7bb6c45a7d29e	2	2	vendor_recommendation	6	VENDOR	MEDIUM	Stale vendor recommendation: Brake Pad	Vendor recommendation is based on stale data.	{}	vendor_optimization	VENDOR:2:2:stale_vendor_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
15	NTF-2E65B2FD9A04	e6a573899d474ed18fd7bb6c45a7d29e	2	2	procurement_request	PR-B4C407B336AD	PROCUREMENT	MEDIUM	Procurement PENDING_APPROVAL: Brake Pad	Procurement request PR-B4C407B336AD is PENDING_APPROVAL.	{"request_id": "PR-B4C407B336AD", "status": "PENDING_APPROVAL", "stale_assessment": true, "stale_vendor_recommendation": true}	procurement	PROCUREMENT:2:2:procurement_pending_approval	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
5	NTF-85899A2A61B1	9d22630f8c8a4b23b14e4bf57f3267de	3	3	health_assessment	3	HEALTH	CRITICAL	Health risk: Brake Pad on LIVE-FLEET-03	Health status CRITICAL, failure probability 1.0, RUL 13.73 days.	{"health_status": "CRITICAL", "failure_probability": 1.0, "predicted_rul": 13.73, "confidence": "HIGH", "conflicts": [], "data_gaps": []}	health_assessment	HEALTH:3:3:health_risk	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
6	NTF-5223322A97CA	9d22630f8c8a4b23b14e4bf57f3267de	3	3	sensor_reading	90	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 1645s old.	{"age_seconds": 1645}	telemetry	DATA:3:3:stale_telemetry	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
7	NTF-980DACC704C0	9d22630f8c8a4b23b14e4bf57f3267de	3	3	maintenance_recommendation	6	MAINTENANCE	CRITICAL	Maintenance action required: Brake Pad	Priority URGENT; RUL 13.73 days; failure probability 1.0.	{"priority": "URGENT", "health_status": "CRITICAL", "predicted_rul": 13.73, "failure_probability": 1.0, "maintenance_window": "IMMEDIATE"}	maintenance_scheduling	MAINTENANCE:3:3:action_required	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
8	NTF-FE423522F4C7	9d22630f8c8a4b23b14e4bf57f3267de	4	4	health_assessment	4	HEALTH	CRITICAL	Health risk: Brake Pad on LIVE-FLEET-04	Health status CRITICAL, failure probability 1.0, RUL 7.99 days.	{"health_status": "CRITICAL", "failure_probability": 1.0, "predicted_rul": 7.99, "confidence": "HIGH", "conflicts": [], "data_gaps": []}	health_assessment	HEALTH:4:4:health_risk	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
27	NTF-825501E2690B	54eb7f763a2a465ea6576de82ecf0845	1	1	sensor_reading	121	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 452s old.	{"age_seconds": 452}	telemetry	DATA:1:1:stale_telemetry	UNREAD	\N	\N	\N	\N	1	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:53.540849
28	NTF-B5E8FA2D3601	54eb7f763a2a465ea6576de82ecf0845	2	2	sensor_reading	60	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 1650s old.	{"age_seconds": 1650}	telemetry	DATA:2:2:stale_telemetry	UNREAD	\N	\N	\N	\N	1	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:53.540849
9	NTF-6A78822CBBAB	9d22630f8c8a4b23b14e4bf57f3267de	4	4	sensor_reading	120	DATA	MEDIUM	Stale telemetry: Brake Pad	Latest reading is 1640s old.	{"age_seconds": 1640}	telemetry	DATA:4:4:stale_telemetry	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
10	NTF-0F61C10EDD16	9d22630f8c8a4b23b14e4bf57f3267de	4	4	maintenance_recommendation	5	MAINTENANCE	CRITICAL	Maintenance action required: Brake Pad	Priority URGENT; RUL 7.99 days; failure probability 1.0.	{"priority": "URGENT", "health_status": "CRITICAL", "predicted_rul": 7.99, "failure_probability": 1.0, "maintenance_window": "IMMEDIATE"}	maintenance_scheduling	MAINTENANCE:4:4:action_required	UNREAD	\N	\N	\N	\N	4	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:35:56.715124
17	NTF-F10FCEC7FDEC	e6a573899d474ed18fd7bb6c45a7d29e	3	3	health_assessment	3	DATA	MEDIUM	Stale health assessment: Brake Pad	Health assessment is stale; refresh before acting.	{"assessment_id": 3, "created_at": "2026-11-29T11:26:32.611893"}	health_assessment	DATA:3:3:stale_assessment	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
18	NTF-0F05F3BA04D4	e6a573899d474ed18fd7bb6c45a7d29e	3	3	maintenance_recommendation	14	MAINTENANCE	MEDIUM	Stale maintenance recommendation: Brake Pad	Maintenance recommendation is based on stale assessment.	{"stale_reason": "age_exceeded"}	maintenance_scheduling	MAINTENANCE:3:3:stale_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
19	NTF-B15AF4978831	e6a573899d474ed18fd7bb6c45a7d29e	3	3	vendor_recommendation	7	VENDOR	MEDIUM	Stale vendor recommendation: Brake Pad	Vendor recommendation is based on stale data.	{}	vendor_optimization	VENDOR:3:3:stale_vendor_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
20	NTF-86952A1749AB	e6a573899d474ed18fd7bb6c45a7d29e	3	3	procurement_request	PR-FB95FD6A730D	PROCUREMENT	MEDIUM	Procurement PENDING_APPROVAL: Brake Pad	Procurement request PR-FB95FD6A730D is PENDING_APPROVAL.	{"request_id": "PR-FB95FD6A730D", "status": "PENDING_APPROVAL", "stale_assessment": true, "stale_vendor_recommendation": true}	procurement	PROCUREMENT:3:3:procurement_pending_approval	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
21	NTF-C8B282A67BB4	e6a573899d474ed18fd7bb6c45a7d29e	3	3	procurement_request	PR-FB95FD6A730D	PROCUREMENT	MEDIUM	Stale procurement data: Brake Pad	Procurement request uses stale assessment/vendor data.	{"request_id": "PR-FB95FD6A730D"}	procurement	PROCUREMENT:3:3:procurement_stale_data	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
24	NTF-F8262EFD04FE	e6a573899d474ed18fd7bb6c45a7d29e	4	4	vendor_recommendation	8	VENDOR	MEDIUM	Stale vendor recommendation: Brake Pad	Vendor recommendation is based on stale data.	{}	vendor_optimization	VENDOR:4:4:stale_vendor_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
22	NTF-F927B9358021	e6a573899d474ed18fd7bb6c45a7d29e	4	4	health_assessment	4	DATA	MEDIUM	Stale health assessment: Brake Pad	Health assessment is stale; refresh before acting.	{"assessment_id": 4, "created_at": "2026-11-29T11:26:37.182395"}	health_assessment	DATA:4:4:stale_assessment	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
23	NTF-3335F2003FD7	e6a573899d474ed18fd7bb6c45a7d29e	4	4	maintenance_recommendation	13	MAINTENANCE	MEDIUM	Stale maintenance recommendation: Brake Pad	Maintenance recommendation is based on stale assessment.	{"stale_reason": "age_exceeded"}	maintenance_scheduling	MAINTENANCE:4:4:stale_recommendation	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
25	NTF-489270BF74D5	e6a573899d474ed18fd7bb6c45a7d29e	4	4	procurement_request	PR-D9E3A2E3465F	PROCUREMENT	MEDIUM	Procurement PENDING_APPROVAL: Brake Pad	Procurement request PR-D9E3A2E3465F is PENDING_APPROVAL.	{"request_id": "PR-D9E3A2E3465F", "status": "PENDING_APPROVAL", "stale_assessment": true, "stale_vendor_recommendation": true}	procurement	PROCUREMENT:4:4:procurement_pending_approval	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
26	NTF-C56FDBF8D5FB	e6a573899d474ed18fd7bb6c45a7d29e	4	4	procurement_request	PR-D9E3A2E3465F	PROCUREMENT	MEDIUM	Stale procurement data: Brake Pad	Procurement request uses stale assessment/vendor data.	{"request_id": "PR-D9E3A2E3465F"}	procurement	PROCUREMENT:4:4:procurement_stale_data	UNREAD	\N	\N	\N	\N	3	2026-11-29 11:53:53.540849	\N	{}	2026-11-29 11:53:24.709003
\.


--
-- Data for Name: procurement_audit_events; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.procurement_audit_events (id, procurement_request_id, event_type, old_status, new_status, reason, actor, created_at) FROM stdin;
1	1	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-29 11:53:14.165217
2	2	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-29 11:53:14.165217
3	3	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-29 11:53:14.165217
4	4	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-29 11:53:14.165217
5	5	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-30 06:04:00.63304
6	6	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-30 06:04:00.63304
7	7	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-30 06:04:00.63304
8	8	CREATED	\N	PENDING_APPROVAL	Procurement request generated from maintenance and vendor recommendations.	procurement-agent	2026-11-30 06:04:00.63304
\.


--
-- Data for Name: procurement_requests; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.procurement_requests (id, request_id, run_id, vehicle_id, component_id, maintenance_recommendation_id, vendor_recommendation_id, component_type, maintenance_priority, quantity, unit_price, total_estimated_cost, currency, estimated_delivery_days, selected_vendor_id, selected_vendor_name, justification, reasoning, evidence, stale_assessment, stale_vendor_recommendation, confidence, status, status_updated_at, approval_reason, approved_by, approved_at, rejection_reason, cancelled_reason, created_at) FROM stdin;
1	PR-B5DFF19261BB	fdbd7c9ae94d4acc85764c7f3e0a8377	1	1	16	5	Brake Pad	LOW	1	1650	1650	INR	7	VND-006	Zeta Auto Supply	Procurement required for Brake Pad on LIVE-FLEET-01: maintenance priority LOW, health GOOD, RUL 32.37 days, failure probability 0.1085. Selected vendor Zeta Auto Supply (score 0.723333).	Procurement request generated for Brake Pad on LIVE-FLEET-01: 1 x Zeta Auto Supply at 1650.0 INR (total 1650.0), estimated delivery 7 days. Priority LOW. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer.	["maintenance_priority=LOW", "health_status=GOOD", "predicted_rul_days=32.37", "failure_probability=0.1085", "vendor=Zeta Auto Supply score=0.723333", "price_snapshot=1650.0 stock_now=6 lead=7"]	f	f	HIGH	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-29 11:53:14.165217
2	PR-B4C407B336AD	fdbd7c9ae94d4acc85764c7f3e0a8377	2	2	15	6	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-02: maintenance priority URGENT, health CRITICAL, RUL 23.78 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-02: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=23.78", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-29 11:53:14.165217
3	PR-FB95FD6A730D	fdbd7c9ae94d4acc85764c7f3e0a8377	3	3	14	7	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-03: maintenance priority URGENT, health CRITICAL, RUL 13.73 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-03: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=13.73", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-29 11:53:14.165217
4	PR-D9E3A2E3465F	fdbd7c9ae94d4acc85764c7f3e0a8377	4	4	13	8	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-04: maintenance priority URGENT, health CRITICAL, RUL 7.99 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-04: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=7.99", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-29 11:53:14.165217
5	PR-D4BBA9DF4F03	39d7f2ec80af4a54913e1067f73c37bd	1	1	32	12	Brake Pad	LOW	1	1650	1650	INR	7	VND-006	Zeta Auto Supply	Procurement required for Brake Pad on LIVE-FLEET-01: maintenance priority LOW, health GOOD, RUL 32.37 days, failure probability 0.1085. Selected vendor Zeta Auto Supply (score 0.723333).	Procurement request generated for Brake Pad on LIVE-FLEET-01: 1 x Zeta Auto Supply at 1650.0 INR (total 1650.0), estimated delivery 7 days. Priority LOW. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=LOW", "health_status=GOOD", "predicted_rul_days=32.37", "failure_probability=0.1085", "vendor=Zeta Auto Supply score=0.723333", "price_snapshot=1650.0 stock_now=6 lead=7", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-30 06:04:00.63304
6	PR-299B82F9F06D	39d7f2ec80af4a54913e1067f73c37bd	2	2	31	13	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-02: maintenance priority URGENT, health CRITICAL, RUL 23.78 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-02: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=23.78", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-30 06:04:00.63304
7	PR-85CA4918BB02	39d7f2ec80af4a54913e1067f73c37bd	3	3	30	14	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-03: maintenance priority URGENT, health CRITICAL, RUL 13.73 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-03: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=13.73", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-30 06:04:00.63304
8	PR-6773F39CA0EC	39d7f2ec80af4a54913e1067f73c37bd	4	4	29	15	Brake Pad	URGENT	1	2200	2200	INR	1	VND-003	Gamma Components	Procurement required for Brake Pad on LIVE-FLEET-04: maintenance priority URGENT, health CRITICAL, RUL 7.99 days, failure probability 1.0. Selected vendor Gamma Components (score 0.844).	Procurement request generated for Brake Pad on LIVE-FLEET-04: 1 x Gamma Components at 2200.0 INR (total 2200.0), estimated delivery 1 days. Priority URGENT. Simulated procurement request only. Not a purchase order, payment, or external vendor commitment. Verify terms with a qualified procurement officer. Underlying health assessment is stale; refresh before approval. Underlying vendor recommendation is stale; refresh before approval.	["maintenance_priority=URGENT", "health_status=CRITICAL", "predicted_rul_days=7.99", "failure_probability=1.0", "vendor=Gamma Components score=0.844", "price_snapshot=2200.0 stock_now=20 lead=1", "stale_assessment: refresh health assessment", "stale_vendor_recommendation: refresh vendor optimization"]	t	t	MEDIUM	PENDING_APPROVAL	\N	\N	\N	\N	\N	\N	2026-11-30 06:04:00.63304
\.


--
-- Data for Name: rul_predictions; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.rul_predictions (id, vehicle_id, component_id, predicted_rul, model_name, prediction_timestamp) FROM stdin;
\.


--
-- Data for Name: rul_uncertainty; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.rul_uncertainty (id, vehicle_id, component_id, predicted_rul, uncertainty, lower_bound, upper_bound, prediction_timestamp, model_name, uncertainty_method) FROM stdin;
1	1	1	32.19	1.83	28.6	35.79	2026-11-29 11:26:22.438429	LSTM	Monte Carlo Dropout
2	2	2	23.78	1.14	21.54	26.02	2026-11-29 11:26:27.919971	LSTM	Monte Carlo Dropout
3	3	3	13.73	0.53	12.7	14.77	2026-11-29 11:26:32.505707	LSTM	Monte Carlo Dropout
4	4	4	7.99	0.32	7.37	8.62	2026-11-29 11:26:37.073791	LSTM	Monte Carlo Dropout
5	1	1	32.58	2.08	28.51	36.66	2026-11-29 11:34:39.192674	LSTM	Monte Carlo Dropout
6	1	1	32.37	1.92	28.61	36.14	2026-11-29 11:46:48.129033	LSTM	Monte Carlo Dropout
7	3	3	12.85	0.44	12	13.71	2026-11-29 12:17:56.88612	LSTM	Monte Carlo Dropout
8	1	1	31.61	1.59	28.5	34.72	2026-11-30 05:38:48.621552	LSTM	Monte Carlo Dropout
9	1	1	30.85	1.85	27.22	34.49	2026-11-30 06:00:48.851358	LSTM	Monte Carlo Dropout
10	1	1	31.35	1.88	27.67	35.02	2026-11-30 06:16:26.239606	LSTM	Monte Carlo Dropout
\.


--
-- Data for Name: sensor_reading; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.sensor_reading (id, vehicle_id, component_id, "timestamp", temperature, thickness, braking_frequency, mileage) FROM stdin;
1	1	1	2026-11-29 11:26:17.875649	68.11	9.49	10	15001.49
2	1	1	2026-11-29 11:26:17.881073	69.56	9.49	6	15004.27
3	1	1	2026-11-29 11:26:17.884607	66.9	9.48	5	15005.46
4	1	1	2026-11-29 11:26:17.88813	67.25	9.48	6	15006.86
5	1	1	2026-11-29 11:26:17.891461	74.01	9.48	10	15008.76
6	1	1	2026-11-29 11:26:17.894456	71.49	9.47	7	15011.37
7	1	1	2026-11-29 11:26:17.897794	71.23	9.47	10	15012.8
8	1	1	2026-11-29 11:26:17.900995	64.42	9.46	7	15014.52
9	1	1	2026-11-29 11:26:17.904584	69.44	9.46	7	15016.98
10	1	1	2026-11-29 11:26:17.907911	67.05	9.45	9	15018.13
11	1	1	2026-11-29 11:26:17.911112	71.69	9.44	7	15020.86
12	1	1	2026-11-29 11:26:17.914284	67.72	9.44	9	15023.18
13	1	1	2026-11-29 11:26:17.917386	73.25	9.43	7	15025.91
14	1	1	2026-11-29 11:26:17.920562	67.38	9.43	8	15027.64
15	1	1	2026-11-29 11:26:17.92389	66.95	9.42	7	15030.05
16	1	1	2026-11-29 11:26:17.926711	73.48	9.41	10	15031.39
17	1	1	2026-11-29 11:26:17.929535	69.45	9.41	10	15032.93
18	1	1	2026-11-29 11:26:17.932872	73.88	9.4	10	15034.58
19	1	1	2026-11-29 11:26:17.935933	63.29	9.4	5	15036.21
20	1	1	2026-11-29 11:26:17.938955	64.06	9.39	7	15038.34
21	1	1	2026-11-29 11:26:17.942162	70.15	9.39	10	15040.13
22	1	1	2026-11-29 11:26:17.945491	71.59	9.38	10	15041.63
23	1	1	2026-11-29 11:26:17.948706	71.19	9.38	9	15043.48
24	1	1	2026-11-29 11:26:17.951753	69.79	9.37	9	15046.48
25	1	1	2026-11-29 11:26:17.955084	70.74	9.36	9	15049.2
26	1	1	2026-11-29 11:26:17.958326	68.47	9.36	6	15051.05
27	1	1	2026-11-29 11:26:17.961413	64.85	9.35	5	15052.98
28	1	1	2026-11-29 11:26:17.964563	73.11	9.34	7	15054.01
29	1	1	2026-11-29 11:26:17.967626	68.15	9.34	10	15056.51
30	1	1	2026-11-29 11:26:17.970884	70.4	9.33	10	15057.82
31	2	2	2026-11-29 11:26:23.36757	68.66	7.98	9	30004.84
32	2	2	2026-11-29 11:26:23.371162	84.52	7.97	19	30007.65
33	2	2	2026-11-29 11:26:23.374596	88.69	7.95	23	30010.96
34	2	2	2026-11-29 11:26:23.377879	93.87	7.93	25	30013.53
35	2	2	2026-11-29 11:26:23.380934	74.31	7.92	9	30016.04
36	2	2	2026-11-29 11:26:23.383898	69.81	7.9	11	30017.55
37	2	2	2026-11-29 11:26:23.387268	84.97	7.89	20	30020.85
38	2	2	2026-11-29 11:26:23.390468	79.64	7.87	20	30022.6
39	2	2	2026-11-29 11:26:23.393447	74.19	7.86	9	30027.15
40	2	2	2026-11-29 11:26:23.396471	90.04	7.84	24	30031.41
41	2	2	2026-11-29 11:26:23.399487	66.74	7.83	9	30035.55
42	2	2	2026-11-29 11:26:23.402379	79.9	7.82	18	30038.31
43	2	2	2026-11-29 11:26:23.405495	77.88	7.8	12	30039.51
44	2	2	2026-11-29 11:26:23.408719	77.88	7.79	16	30042.93
45	2	2	2026-11-29 11:26:23.411688	91.63	7.78	25	30047.53
46	2	2	2026-11-29 11:26:23.414634	84.95	7.78	19	30052.39
47	2	2	2026-11-29 11:26:23.417798	70.58	7.76	10	30056.89
48	2	2	2026-11-29 11:26:23.421002	75.14	7.75	12	30060.65
49	2	2	2026-11-29 11:26:23.424325	84.63	7.75	21	30061.66
50	2	2	2026-11-29 11:26:23.427488	69.46	7.74	11	30065.75
51	2	2	2026-11-29 11:26:23.430464	77.79	7.73	18	30067.78
52	2	2	2026-11-29 11:26:23.433413	89.84	7.71	22	30070.33
53	2	2	2026-11-29 11:26:23.436439	66.73	7.7	9	30075.07
54	2	2	2026-11-29 11:26:23.439858	80.94	7.68	20	30077.69
55	2	2	2026-11-29 11:26:23.443079	89.32	7.67	21	30080.07
56	2	2	2026-11-29 11:26:23.44642	75.98	7.66	13	30081.83
57	2	2	2026-11-29 11:26:23.449505	72.5	7.64	9	30083.71
58	2	2	2026-11-29 11:26:23.452549	79.57	7.62	14	30088
59	2	2	2026-11-29 11:26:23.455878	81.25	7.6	20	30089.25
60	2	2	2026-11-29 11:26:23.459053	64.84	7.59	8	30093.64
61	3	3	2026-11-29 11:26:28.042447	102.4	6.47	31	52003.58
62	3	3	2026-11-29 11:26:28.045676	98.25	6.46	30	52007.17
63	3	3	2026-11-29 11:26:28.049236	82.6	6.42	18	52013.61
64	3	3	2026-11-29 11:26:28.052499	99.34	6.4	27	52018.64
65	3	3	2026-11-29 11:26:28.055979	97.18	6.38	28	52023.05
66	3	3	2026-11-29 11:26:28.05925	88.72	6.36	23	52026.52
67	3	3	2026-11-29 11:26:28.062491	94.68	6.34	28	52034.37
68	3	3	2026-11-29 11:26:28.065625	86.25	6.32	19	52039.75
69	3	3	2026-11-29 11:26:28.068944	90.69	6.3	24	52043.99
70	3	3	2026-11-29 11:26:28.072272	83.23	6.27	19	52050.39
71	3	3	2026-11-29 11:26:28.075505	90.19	6.24	19	52057.61
72	3	3	2026-11-29 11:26:28.078683	97.3	6.21	28	52062.88
73	3	3	2026-11-29 11:26:28.081979	103.51	6.19	35	52070.85
74	3	3	2026-11-29 11:26:28.085315	100.96	6.15	29	52077.54
75	3	3	2026-11-29 11:26:28.088753	92.77	6.13	26	52080.61
76	3	3	2026-11-29 11:26:28.092017	107.43	6.1	35	52085.39
77	3	3	2026-11-29 11:26:28.095112	92.85	6.08	24	52088.95
78	3	3	2026-11-29 11:26:28.098248	96.07	6.06	25	52094.12
79	3	3	2026-11-29 11:26:28.101606	89.56	6.04	19	52097.83
80	3	3	2026-11-29 11:26:28.104988	87.8	6.01	18	52104.06
81	3	3	2026-11-29 11:26:28.10814	91.94	5.99	26	52107.95
82	3	3	2026-11-29 11:26:28.110932	107.06	5.97	34	52115.16
83	3	3	2026-11-29 11:26:28.113744	85.59	5.94	19	52119.47
84	3	3	2026-11-29 11:26:28.116928	93.97	5.91	20	52126.41
85	3	3	2026-11-29 11:26:28.12023	99.06	5.88	28	52130.83
86	3	3	2026-11-29 11:26:28.123699	96.41	5.86	27	52138.24
87	3	3	2026-11-29 11:26:28.127164	99.13	5.84	32	52145.96
88	3	3	2026-11-29 11:26:28.130333	87.14	5.82	22	52152.22
89	3	3	2026-11-29 11:26:28.133549	99.24	5.79	32	52159.07
90	3	3	2026-11-29 11:26:28.136724	98.66	5.76	26	52163.88
91	4	4	2026-11-29 11:26:32.625686	108.78	5.46	33	68005.82
92	4	4	2026-11-29 11:26:32.629198	95.72	5.43	25	68011.52
93	4	4	2026-11-29 11:26:32.632714	108.16	5.38	28	68019.42
94	4	4	2026-11-29 11:26:32.636038	118.47	5.34	44	68028.79
95	4	4	2026-11-29 11:26:32.639424	101.91	5.28	29	68037.1
96	4	4	2026-11-29 11:26:32.642676	103.53	5.25	27	68041.44
97	4	4	2026-11-29 11:26:32.645804	97.92	5.21	26	68050.09
98	4	4	2026-11-29 11:26:32.6492	107.94	5.18	35	68058.6
99	4	4	2026-11-29 11:26:32.654128	114.84	5.13	35	68068.21
100	4	4	2026-11-29 11:26:32.657405	120.81	5.07	41	68076.6
101	4	4	2026-11-29 11:26:32.660673	121.54	5.02	45	68083.56
102	4	4	2026-11-29 11:26:32.663999	117.32	4.98	36	68091.31
103	4	4	2026-11-29 11:26:32.667459	97.5	4.93	25	68097.86
104	4	4	2026-11-29 11:26:32.670769	106.34	4.87	31	68102.72
105	4	4	2026-11-29 11:26:32.67399	117.34	4.83	39	68107.09
106	4	4	2026-11-29 11:26:32.677146	120.32	4.8	41	68116.24
107	4	4	2026-11-29 11:26:32.680057	124.21	4.76	45	68122.05
108	4	4	2026-11-29 11:26:32.682942	101.1	4.72	30	68128.45
109	4	4	2026-11-29 11:26:32.686092	98.63	4.66	28	68136.73
110	4	4	2026-11-29 11:26:32.689383	120.58	4.62	44	68142.71
111	4	4	2026-11-29 11:26:32.69249	109.85	4.57	32	68150.69
112	4	4	2026-11-29 11:26:32.695623	113.28	4.51	40	68158.27
113	4	4	2026-11-29 11:26:32.698836	113.04	4.48	33	68165.94
114	4	4	2026-11-29 11:26:32.702128	106.34	4.45	27	68170.73
115	4	4	2026-11-29 11:26:32.705121	117.35	4.41	37	68178.72
116	4	4	2026-11-29 11:26:32.708263	120.36	4.36	39	68186.62
117	4	4	2026-11-29 11:26:32.711379	108.42	4.31	33	68192.88
118	4	4	2026-11-29 11:26:32.714532	123.03	4.28	41	68200.42
119	4	4	2026-11-29 11:26:32.717791	112.94	4.24	38	68209.74
120	4	4	2026-11-29 11:26:32.721166	110.33	4.18	31	68219.27
121	1	1	2026-11-29 11:46:20.861992	72.5	9.3	12	24505
122	1	1	2026-11-29 12:05:48.894832	64.62	9.29	7	24506.37
123	1	1	2026-11-29 12:05:54.393124	70.95	9.29	9	24507.61
124	1	1	2026-11-29 12:05:58.922037	75.45	9.28	8	24510.07
125	1	1	2026-11-29 12:15:00.60811	68.03	9.28	7	24512.89
126	1	1	2026-11-29 12:15:13.179231	66.66	9.28	7	24515.54
127	1	1	2026-11-29 12:15:18.194213	63.16	9.27	6	24518
128	1	1	2026-11-29 12:15:23.210016	66.58	9.26	6	24519.48
129	1	1	2026-11-29 12:15:28.224762	67.34	9.25	7	24522.21
130	1	1	2026-11-29 12:15:33.239447	74.2	9.25	9	24524.27
131	1	1	2026-11-29 12:15:38.251529	69.89	9.24	6	24525.85
132	1	1	2026-11-29 12:15:43.276175	73.04	9.23	8	24527.11
133	3	3	2026-11-29 12:16:44.027905	91.82	5.73	20	52167.81
134	3	3	2026-11-29 12:16:49.050789	92.42	5.71	26	52171.73
135	3	3	2026-11-29 12:16:54.068121	109.47	5.69	34	52178.73
136	3	3	2026-11-29 12:16:59.081421	104.25	5.67	32	52185.37
137	3	3	2026-11-29 12:17:04.094766	99.43	5.65	29	52192.91
138	3	3	2026-11-29 12:17:09.108712	94.46	5.63	26	52200.02
139	3	3	2026-11-29 12:17:14.123592	89.76	5.6	24	52206.67
140	1	1	2026-11-29 12:51:04.415156	69.84	9.22	10	24529.09
141	1	1	2026-11-29 12:51:09.441183	69.21	9.21	6	24530.73
142	1	1	2026-11-29 12:51:14.456185	66.56	9.2	5	24533.22
143	1	1	2026-11-29 12:51:19.469971	69.58	9.19	6	24535.85
144	1	1	2026-11-29 12:51:24.484008	74.34	9.19	8	24537.22
145	1	1	2026-11-30 05:39:39.01342	68.68	9.18	5	24538.74
146	1	1	2026-11-30 05:39:44.028793	69.34	9.17	6	24540.89
147	1	1	2026-11-30 05:39:49.041268	66.91	9.16	5	24543.25
148	1	1	2026-11-30 05:39:54.053362	69.76	9.15	8	24545.83
149	1	1	2026-11-30 05:39:59.064959	73.8	9.14	8	24548.6
150	1	1	2026-11-30 06:00:09.299684	67.63	9.13	9	24550.2
151	1	1	2026-11-30 06:00:14.318511	70.94	9.12	9	24552.28
152	1	1	2026-11-30 06:00:19.331435	66.55	9.11	7	24555.13
153	1	1	2026-11-30 06:00:24.346	66.49	9.1	6	24557.96
154	1	1	2026-11-30 06:00:29.358098	69.15	9.1	7	24559.8
\.


--
-- Data for Name: vehicles; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.vehicles (id, vehicle_id, vehicle_model, manufacture_year, mileage, created_at, updated_at) FROM stdin;
1	LIVE-FLEET-01	CityHatch	2023	15000	2026-11-29 11:26:17.860981	2026-11-29 11:26:17.860984
2	LIVE-FLEET-02	Sedan	2022	30000	2026-11-29 11:26:23.361081	2026-11-29 11:26:23.361083
3	LIVE-FLEET-03	SUV	2021	52000	2026-11-29 11:26:28.035092	2026-11-29 11:26:28.035094
4	LIVE-FLEET-04	Taxi	2020	68000	2026-11-29 11:26:32.618411	2026-11-29 11:26:32.618414
\.


--
-- Data for Name: vendor_recommendations; Type: TABLE DATA; Schema: public; Owner: smartfleet_user
--

COPY public.vendor_recommendations (id, run_id, vehicle_id, component_id, recommendation_id, component_type, maintenance_priority, vendor_id, vendor_name, vendor_score, rank_position, price, stock_quantity, lead_time_days, rating, warranty_months, score_breakdown, ranked_vendors, reasoning, evidence, stale_assessment, confidence, status, created_at) FROM stdin;
1	b3a48ebd64f740d29214d0ec2f1eee3c	1	1	8	Brake Pad	LOW	VND-006	Zeta Auto Supply	0.723333	1	1650	6	7	4.3	18	{"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}	[{"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.723333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 1}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.688333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.35, "availability": 0.1, "delivery": 0.033333, "rating": 0.205, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 2}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.68, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.2, "availability": 0.1, "delivery": 0.083333, "rating": 0.23, "warranty": 0.066667}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 3}, {"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.64, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.1, "delivery": 0.1, "rating": 0.24, "warranty": 0.2}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 4}]	Recommended vendor: Zeta Auto Supply (score 0.723333) for Brake Pad on LIVE-FLEET-01 (priority LOW). Top contributing factor: price (weight 0.35). Urgency-adjusted weights: {'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering.	["priority=LOW", "urgency_weights={'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}", "best_vendor=Zeta Auto Supply score=0.723333", "price=1650.0 stock=6 lead=7d rating=4.3 warranty=18mo"]	f	HIGH	RECOMMENDED	2026-11-29 11:35:40.621248
2	b3a48ebd64f740d29214d0ec2f1eee3c	2	2	7	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-02 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo"]	f	MEDIUM	RECOMMENDED	2026-11-29 11:35:40.621248
3	b3a48ebd64f740d29214d0ec2f1eee3c	3	3	6	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-03 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo"]	f	HIGH	RECOMMENDED	2026-11-29 11:35:40.621248
4	b3a48ebd64f740d29214d0ec2f1eee3c	4	4	5	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-04 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo"]	f	HIGH	RECOMMENDED	2026-11-29 11:35:40.621248
5	e5dc74494fa24b3daed72d9169e07724	1	1	16	Brake Pad	LOW	VND-006	Zeta Auto Supply	0.723333	1	1650	6	7	4.3	18	{"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}	[{"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.723333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 1}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.688333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.35, "availability": 0.1, "delivery": 0.033333, "rating": 0.205, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 2}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.68, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.2, "availability": 0.1, "delivery": 0.083333, "rating": 0.23, "warranty": 0.066667}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 3}, {"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.64, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.1, "delivery": 0.1, "rating": 0.24, "warranty": 0.2}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 4}]	Recommended vendor: Zeta Auto Supply (score 0.723333) for Brake Pad on LIVE-FLEET-01 (priority LOW). Top contributing factor: price (weight 0.35). Urgency-adjusted weights: {'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering.	["priority=LOW", "urgency_weights={'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}", "best_vendor=Zeta Auto Supply score=0.723333", "price=1650.0 stock=6 lead=7d rating=4.3 warranty=18mo"]	f	HIGH	RECOMMENDED	2026-11-29 11:52:56.028718
6	e5dc74494fa24b3daed72d9169e07724	2	2	15	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-02 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 11:52:56.028718
7	e5dc74494fa24b3daed72d9169e07724	3	3	14	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-03 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 11:52:56.028718
8	e5dc74494fa24b3daed72d9169e07724	4	4	13	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-04 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 11:52:56.028718
9	f3ef9ffd09264d0aa75e6771b060534b	1	1	24	Brake Pad	LOW	VND-006	Zeta Auto Supply	0.723333	1	1650	6	7	4.3	18	{"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}	[{"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.723333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 1}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.688333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.35, "availability": 0.1, "delivery": 0.033333, "rating": 0.205, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 2}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.68, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.2, "availability": 0.1, "delivery": 0.083333, "rating": 0.23, "warranty": 0.066667}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 3}, {"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.64, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.1, "delivery": 0.1, "rating": 0.24, "warranty": 0.2}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 4}]	Recommended vendor: Zeta Auto Supply (score 0.723333) for Brake Pad on LIVE-FLEET-01 (priority LOW). Top contributing factor: price (weight 0.35). Urgency-adjusted weights: {'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=LOW", "urgency_weights={'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}", "best_vendor=Zeta Auto Supply score=0.723333", "price=1650.0 stock=6 lead=7d rating=4.3 warranty=18mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 12:18:45.542243
10	f3ef9ffd09264d0aa75e6771b060534b	2	2	23	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-02 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 12:18:45.542243
11	f3ef9ffd09264d0aa75e6771b060534b	3	3	22	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-03 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-29 12:18:45.542243
12	d6a1498ba37841c5aed07bb844c68bce	1	1	32	Brake Pad	LOW	VND-006	Zeta Auto Supply	0.723333	1	1650	6	7	4.3	18	{"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}	[{"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.723333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.275, "availability": 0.1, "delivery": 0.0, "rating": 0.215, "warranty": 0.133333}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 1}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.688333, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.35, "availability": 0.1, "delivery": 0.033333, "rating": 0.205, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 2}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.68, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.2, "availability": 0.1, "delivery": 0.083333, "rating": 0.23, "warranty": 0.066667}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 3}, {"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.64, "score_breakdown": {"weights": {"price": 0.35, "availability": 0.1, "delivery": 0.1, "rating": 0.25, "warranty": 0.2}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.1, "delivery": 0.1, "rating": 0.24, "warranty": 0.2}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 4}]	Recommended vendor: Zeta Auto Supply (score 0.723333) for Brake Pad on LIVE-FLEET-01 (priority LOW). Top contributing factor: price (weight 0.35). Urgency-adjusted weights: {'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=LOW", "urgency_weights={'price': 0.35, 'availability': 0.1, 'delivery': 0.1, 'rating': 0.25, 'warranty': 0.2}", "best_vendor=Zeta Auto Supply score=0.723333", "price=1650.0 stock=6 lead=7d rating=4.3 warranty=18mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-30 06:03:02.23777
13	d6a1498ba37841c5aed07bb844c68bce	2	2	31	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-02 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-30 06:03:02.23777
14	d6a1498ba37841c5aed07bb844c68bce	3	3	30	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-03 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-30 06:03:02.23777
15	d6a1498ba37841c5aed07bb844c68bce	4	4	29	Brake Pad	URGENT	VND-003	Gamma Components	0.844	1	2200	20	1	4.8	24	{"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}	[{"vendor": {"vendor_id": "VND-003", "vendor_name": "Gamma Components", "component_type": "Brake Pad", "active": true, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-003", "vendor_name": "Gamma Components", "score": 0.844, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.0, "availability": 1.0, "delivery": 1.0, "rating": 0.96, "warranty": 1.0}, "weighted_contributions": {"price": 0.0, "availability": 0.3, "delivery": 0.3, "rating": 0.144, "warranty": 0.1}}, "price": 2200.0, "stock_quantity": 20, "lead_time_days": 1, "rating": 4.8, "warranty_months": 24, "rank": 1}, {"vendor": {"vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "component_type": "Brake Pad", "active": true, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-001", "vendor_name": "Alpha Brake Supply", "score": 0.807048, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.571429, "availability": 1.0, "delivery": 0.833333, "rating": 0.92, "warranty": 0.333333}, "weighted_contributions": {"price": 0.085714, "availability": 0.3, "delivery": 0.25, "rating": 0.138, "warranty": 0.033333}}, "price": 1800.0, "stock_quantity": 12, "lead_time_days": 2, "rating": 4.6, "warranty_months": 12, "rank": 2}, {"vendor": {"vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "component_type": "Brake Pad", "active": true, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-002", "vendor_name": "Beta Auto Parts", "score": 0.673, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 1.0, "availability": 1.0, "delivery": 0.333333, "rating": 0.82, "warranty": 0.0}, "weighted_contributions": {"price": 0.15, "availability": 0.3, "delivery": 0.1, "rating": 0.123, "warranty": 0.0}}, "price": 1500.0, "stock_quantity": 4, "lead_time_days": 5, "rating": 4.1, "warranty_months": 6, "rank": 3}, {"vendor": {"vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "component_type": "Brake Pad", "active": true, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "notes": "Synthetic prototype vendor data only."}, "vendor_id": "VND-006", "vendor_name": "Zeta Auto Supply", "score": 0.613524, "score_breakdown": {"weights": {"price": 0.15, "availability": 0.3, "delivery": 0.3, "rating": 0.15, "warranty": 0.1}, "normalized_scores": {"price": 0.785714, "availability": 1.0, "delivery": 0.0, "rating": 0.86, "warranty": 0.666667}, "weighted_contributions": {"price": 0.117857, "availability": 0.3, "delivery": 0.0, "rating": 0.129, "warranty": 0.066667}}, "price": 1650.0, "stock_quantity": 6, "lead_time_days": 7, "rating": 4.3, "warranty_months": 18, "rank": 4}]	Recommended vendor: Gamma Components (score 0.844) for Brake Pad on LIVE-FLEET-04 (priority URGENT). Top contributing factor: availability (weight 0.3). Urgency-adjusted weights: {'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}. Advisory only: synthetic prototype vendor data, not a purchase order. Verify availability, pricing and terms with the vendor before ordering. Underlying assessment is stale; verify before acting.	["priority=URGENT", "urgency_weights={'price': 0.15, 'availability': 0.3, 'delivery': 0.3, 'rating': 0.15, 'warranty': 0.1}", "best_vendor=Gamma Components score=0.844", "price=2200.0 stock=20 lead=1d rating=4.8 warranty=24mo", "stale assessment: verify before acting"]	t	MEDIUM	RECOMMENDED	2026-11-30 06:03:02.23777
\.


--
-- Name: components_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.components_id_seq', 16, true);


--
-- Name: cost_forecasts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.cost_forecasts_id_seq', 4, true);


--
-- Name: digital_twin_states_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.digital_twin_states_id_seq', 30, true);


--
-- Name: failure_probability_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.failure_probability_id_seq', 10, true);


--
-- Name: health_assessments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.health_assessments_id_seq', 6, true);


--
-- Name: maintenance_recommendations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.maintenance_recommendations_id_seq', 32, true);


--
-- Name: notification_runs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.notification_runs_id_seq', 4, true);


--
-- Name: notifications_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.notifications_id_seq', 28, true);


--
-- Name: procurement_audit_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.procurement_audit_events_id_seq', 8, true);


--
-- Name: procurement_requests_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.procurement_requests_id_seq', 8, true);


--
-- Name: rul_predictions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.rul_predictions_id_seq', 1, false);


--
-- Name: rul_uncertainty_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.rul_uncertainty_id_seq', 10, true);


--
-- Name: sensor_reading_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.sensor_reading_id_seq', 154, true);


--
-- Name: vehicles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.vehicles_id_seq', 4, true);


--
-- Name: vendor_recommendations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: smartfleet_user
--

SELECT pg_catalog.setval('public.vendor_recommendations_id_seq', 15, true);


--
-- Name: components components_component_serial_number_key; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.components
    ADD CONSTRAINT components_component_serial_number_key UNIQUE (component_serial_number);


--
-- Name: components components_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.components
    ADD CONSTRAINT components_pkey PRIMARY KEY (id);


--
-- Name: cost_forecasts cost_forecasts_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.cost_forecasts
    ADD CONSTRAINT cost_forecasts_pkey PRIMARY KEY (id);


--
-- Name: digital_twin_states digital_twin_states_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.digital_twin_states
    ADD CONSTRAINT digital_twin_states_pkey PRIMARY KEY (id);


--
-- Name: failure_probability failure_probability_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.failure_probability
    ADD CONSTRAINT failure_probability_pkey PRIMARY KEY (id);


--
-- Name: health_assessments health_assessments_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.health_assessments
    ADD CONSTRAINT health_assessments_pkey PRIMARY KEY (id);


--
-- Name: maintenance_recommendations maintenance_recommendations_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.maintenance_recommendations
    ADD CONSTRAINT maintenance_recommendations_pkey PRIMARY KEY (id);


--
-- Name: notification_runs notification_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notification_runs
    ADD CONSTRAINT notification_runs_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: procurement_audit_events procurement_audit_events_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_audit_events
    ADD CONSTRAINT procurement_audit_events_pkey PRIMARY KEY (id);


--
-- Name: procurement_requests procurement_requests_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests
    ADD CONSTRAINT procurement_requests_pkey PRIMARY KEY (id);


--
-- Name: rul_predictions rul_predictions_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_predictions
    ADD CONSTRAINT rul_predictions_pkey PRIMARY KEY (id);


--
-- Name: rul_uncertainty rul_uncertainty_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_uncertainty
    ADD CONSTRAINT rul_uncertainty_pkey PRIMARY KEY (id);


--
-- Name: sensor_reading sensor_reading_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.sensor_reading
    ADD CONSTRAINT sensor_reading_pkey PRIMARY KEY (id);


--
-- Name: vehicles vehicles_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vehicles
    ADD CONSTRAINT vehicles_pkey PRIMARY KEY (id);


--
-- Name: vehicles vehicles_vehicle_id_key; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vehicles
    ADD CONSTRAINT vehicles_vehicle_id_key UNIQUE (vehicle_id);


--
-- Name: vendor_recommendations vendor_recommendations_pkey; Type: CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vendor_recommendations
    ADD CONSTRAINT vendor_recommendations_pkey PRIMARY KEY (id);


--
-- Name: ix_components_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_components_id ON public.components USING btree (id);


--
-- Name: ix_cost_forecasts_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_cost_forecasts_id ON public.cost_forecasts USING btree (id);


--
-- Name: ix_cost_forecasts_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_cost_forecasts_run_id ON public.cost_forecasts USING btree (run_id);


--
-- Name: ix_digital_twin_states_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_digital_twin_states_id ON public.digital_twin_states USING btree (id);


--
-- Name: ix_health_assessments_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_health_assessments_id ON public.health_assessments USING btree (id);


--
-- Name: ix_maintenance_recommendations_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_maintenance_recommendations_id ON public.maintenance_recommendations USING btree (id);


--
-- Name: ix_maintenance_recommendations_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_maintenance_recommendations_run_id ON public.maintenance_recommendations USING btree (run_id);


--
-- Name: ix_notification_runs_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_notification_runs_id ON public.notification_runs USING btree (id);


--
-- Name: ix_notification_runs_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE UNIQUE INDEX ix_notification_runs_run_id ON public.notification_runs USING btree (run_id);


--
-- Name: ix_notifications_dedup_key; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_notifications_dedup_key ON public.notifications USING btree (dedup_key);


--
-- Name: ix_notifications_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_notifications_id ON public.notifications USING btree (id);


--
-- Name: ix_notifications_notification_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE UNIQUE INDEX ix_notifications_notification_id ON public.notifications USING btree (notification_id);


--
-- Name: ix_notifications_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_notifications_run_id ON public.notifications USING btree (run_id);


--
-- Name: ix_procurement_audit_events_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_procurement_audit_events_id ON public.procurement_audit_events USING btree (id);


--
-- Name: ix_procurement_audit_events_procurement_request_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_procurement_audit_events_procurement_request_id ON public.procurement_audit_events USING btree (procurement_request_id);


--
-- Name: ix_procurement_requests_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_procurement_requests_id ON public.procurement_requests USING btree (id);


--
-- Name: ix_procurement_requests_request_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE UNIQUE INDEX ix_procurement_requests_request_id ON public.procurement_requests USING btree (request_id);


--
-- Name: ix_procurement_requests_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_procurement_requests_run_id ON public.procurement_requests USING btree (run_id);


--
-- Name: ix_rul_predictions_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_rul_predictions_id ON public.rul_predictions USING btree (id);


--
-- Name: ix_rul_uncertainty_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_rul_uncertainty_id ON public.rul_uncertainty USING btree (id);


--
-- Name: ix_sensor_reading_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_sensor_reading_id ON public.sensor_reading USING btree (id);


--
-- Name: ix_vehicles_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_vehicles_id ON public.vehicles USING btree (id);


--
-- Name: ix_vendor_recommendations_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_vendor_recommendations_id ON public.vendor_recommendations USING btree (id);


--
-- Name: ix_vendor_recommendations_run_id; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE INDEX ix_vendor_recommendations_run_id ON public.vendor_recommendations USING btree (run_id);


--
-- Name: uq_notification_active_dedup; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE UNIQUE INDEX uq_notification_active_dedup ON public.notifications USING btree (dedup_key) WHERE ((status)::text = ANY ((ARRAY['UNREAD'::character varying, 'READ'::character varying, 'ACKNOWLEDGED'::character varying])::text[]));


--
-- Name: uq_procurement_active_mr; Type: INDEX; Schema: public; Owner: smartfleet_user
--

CREATE UNIQUE INDEX uq_procurement_active_mr ON public.procurement_requests USING btree (maintenance_recommendation_id) WHERE ((status)::text = ANY ((ARRAY['PENDING_APPROVAL'::character varying, 'APPROVED'::character varying])::text[]));


--
-- Name: components components_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.components
    ADD CONSTRAINT components_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: digital_twin_states digital_twin_states_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.digital_twin_states
    ADD CONSTRAINT digital_twin_states_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: digital_twin_states digital_twin_states_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.digital_twin_states
    ADD CONSTRAINT digital_twin_states_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: failure_probability failure_probability_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.failure_probability
    ADD CONSTRAINT failure_probability_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: failure_probability failure_probability_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.failure_probability
    ADD CONSTRAINT failure_probability_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: health_assessments health_assessments_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.health_assessments
    ADD CONSTRAINT health_assessments_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: health_assessments health_assessments_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.health_assessments
    ADD CONSTRAINT health_assessments_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: maintenance_recommendations maintenance_recommendations_assessment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.maintenance_recommendations
    ADD CONSTRAINT maintenance_recommendations_assessment_id_fkey FOREIGN KEY (assessment_id) REFERENCES public.health_assessments(id);


--
-- Name: maintenance_recommendations maintenance_recommendations_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.maintenance_recommendations
    ADD CONSTRAINT maintenance_recommendations_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: maintenance_recommendations maintenance_recommendations_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.maintenance_recommendations
    ADD CONSTRAINT maintenance_recommendations_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: notifications notifications_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: notifications notifications_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: procurement_audit_events procurement_audit_events_procurement_request_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_audit_events
    ADD CONSTRAINT procurement_audit_events_procurement_request_id_fkey FOREIGN KEY (procurement_request_id) REFERENCES public.procurement_requests(id);


--
-- Name: procurement_requests procurement_requests_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests
    ADD CONSTRAINT procurement_requests_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: procurement_requests procurement_requests_maintenance_recommendation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests
    ADD CONSTRAINT procurement_requests_maintenance_recommendation_id_fkey FOREIGN KEY (maintenance_recommendation_id) REFERENCES public.maintenance_recommendations(id);


--
-- Name: procurement_requests procurement_requests_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests
    ADD CONSTRAINT procurement_requests_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: procurement_requests procurement_requests_vendor_recommendation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.procurement_requests
    ADD CONSTRAINT procurement_requests_vendor_recommendation_id_fkey FOREIGN KEY (vendor_recommendation_id) REFERENCES public.vendor_recommendations(id);


--
-- Name: rul_predictions rul_predictions_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_predictions
    ADD CONSTRAINT rul_predictions_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: rul_predictions rul_predictions_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_predictions
    ADD CONSTRAINT rul_predictions_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: rul_uncertainty rul_uncertainty_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_uncertainty
    ADD CONSTRAINT rul_uncertainty_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: rul_uncertainty rul_uncertainty_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.rul_uncertainty
    ADD CONSTRAINT rul_uncertainty_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: sensor_reading sensor_reading_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.sensor_reading
    ADD CONSTRAINT sensor_reading_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: sensor_reading sensor_reading_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.sensor_reading
    ADD CONSTRAINT sensor_reading_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- Name: vendor_recommendations vendor_recommendations_component_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vendor_recommendations
    ADD CONSTRAINT vendor_recommendations_component_id_fkey FOREIGN KEY (component_id) REFERENCES public.components(id);


--
-- Name: vendor_recommendations vendor_recommendations_recommendation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vendor_recommendations
    ADD CONSTRAINT vendor_recommendations_recommendation_id_fkey FOREIGN KEY (recommendation_id) REFERENCES public.maintenance_recommendations(id);


--
-- Name: vendor_recommendations vendor_recommendations_vehicle_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: smartfleet_user
--

ALTER TABLE ONLY public.vendor_recommendations
    ADD CONSTRAINT vendor_recommendations_vehicle_id_fkey FOREIGN KEY (vehicle_id) REFERENCES public.vehicles(id);


--
-- PostgreSQL database dump complete
--

\unrestrict qZMjtpDUx41aeUJepekt87vB2Uw9m2bgGKpHTXTx9YIEYOPKF3jLZkyUmDoW8bm

