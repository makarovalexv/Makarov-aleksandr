-- =====================================================
-- 1. ТАБЛИЦА КЛИЕНТОВ
-- =====================================================
CREATE TABLE client (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    passport_data VARCHAR(255) NOT NULL, -- Серия, номер, кем и когда выдан
    is_regular BOOLEAN NOT NULL DEFAULT FALSE, -- Статус постоянного клиента
    discount_percent NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 100),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE client IS 'Справочник клиентов пункта проката';

-- =====================================================
-- 2. ТАБЛИЦА ИНВЕНТАРЯ
-- =====================================================
CREATE TABLE inventory (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(100) NOT NULL,
    inventory_number VARCHAR(50) NOT NULL UNIQUE,
    deposit_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (deposit_amount >= 0),
    hourly_rate NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (hourly_rate >= 0),
    daily_rate NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (daily_rate >= 0),
    current_status VARCHAR(30) NOT NULL DEFAULT 'AVAILABLE' 
        CHECK (current_status IN ('AVAILABLE', 'RENTED', 'MAINTENANCE', 'BROKEN', 'RETIRED')),
    condition_notes TEXT, -- Текущее физическое состояние
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE inventory IS 'Спортивный инвентарь, доступный для проката';
CREATE INDEX idx_inventory_category ON inventory(category);
CREATE INDEX idx_inventory_status ON inventory(current_status);
CREATE INDEX idx_inventory_name ON inventory(name);

-- =====================================================
-- 3. ТАБЛИЦА ДОГОВОРОВ АРЕНДЫ
-- =====================================================
CREATE TABLE rental_contract (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contract_number VARCHAR(30) NOT NULL UNIQUE,
    
    -- Внешние ключи
    client_id BIGINT NOT NULL REFERENCES client(id) ON DELETE RESTRICT,
    inventory_id BIGINT NOT NULL REFERENCES inventory(id) ON DELETE RESTRICT,
    
    -- Даты
    issue_datetime TIMESTAMP NOT NULL,
    planned_return_datetime TIMESTAMP NOT NULL,
    actual_return_datetime TIMESTAMP,
    
    -- Финансы
    deposit_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (deposit_amount >= 0),
    base_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (base_amount >= 0),
    discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    fine_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (fine_amount >= 0),
    total_amount NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    deposit_return_amount NUMERIC(12,2) CHECK (deposit_return_amount IS NULL OR deposit_return_amount >= 0),
    
    -- Статус и примечания
    status VARCHAR(30) NOT NULL DEFAULT 'DRAFT' 
        CHECK (status IN ('DRAFT', 'ACTIVE', 'EXTENDED', 'RETURNED', 'CLOSED', 'OVERDUE', 'CANCELLED')),
    notes TEXT,
    
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Бизнес-ограничения
    CONSTRAINT chk_contract_dates CHECK (planned_return_datetime > issue_datetime),
    CONSTRAINT chk_actual_return_date CHECK (actual_return_datetime IS NULL OR actual_return_datetime >= issue_datetime),
    CONSTRAINT chk_discount_limit CHECK (discount_amount <= base_amount)
);

COMMENT ON TABLE rental_contract IS 'Договоры проката спортивного инвентаря';
CREATE INDEX idx_contract_client ON rental_contract(client_id);
CREATE INDEX idx_contract_inventory ON rental_contract(inventory_id);
CREATE INDEX idx_contract_status ON rental_contract(status);
CREATE INDEX idx_contract_dates ON rental_contract(issue_datetime, planned_return_datetime);

-- =====================================================
-- ТРИГГЕР АВТОМАТИЧЕСКОГО ОБНОВЛЕНИЯ updated_at
-- =====================================================
CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_client_updated BEFORE UPDATE ON client FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
CREATE TRIGGER trg_inventory_updated BEFORE UPDATE ON inventory FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
CREATE TRIGGER trg_contract_updated BEFORE UPDATE ON rental_contract FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

-- =====================================================
-- ТРИГГЕР КОНТРОЛЯ: ОДИН ИНВЕНТАРЬ = ОДИН АКТИВНЫЙ ДОГОВОР
-- =====================================================
CREATE OR REPLACE FUNCTION fn_check_single_active_rental()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status IN ('ACTIVE', 'EXTENDED', 'OVERDUE') THEN
        IF EXISTS (
            SELECT 1 FROM rental_contract rc
            WHERE rc.inventory_id = NEW.inventory_id
              AND rc.id IS DISTINCT FROM NEW.id
              AND rc.status IN ('ACTIVE', 'EXTENDED', 'OVERDUE')
        ) THEN
            RAISE EXCEPTION 'Инвентарь % уже находится в аренде', NEW.inventory_id;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_active_rental
BEFORE INSERT OR UPDATE ON rental_contract
FOR EACH ROW EXECUTE FUNCTION fn_check_single_active_rental();

-- =====================================================
-- ПРЕДСТАВЛЕНИЯ ДЛЯ БЫСТРОГО ДОСТУПА И СТАТИСТИКИ
-- =====================================================
CREATE OR REPLACE VIEW v_available_inventory AS
SELECT id, inventory_number, name, category, deposit_amount, hourly_rate, daily_rate, condition_notes
FROM inventory
WHERE current_status = 'AVAILABLE' AND is_active = TRUE;

CREATE OR REPLACE VIEW v_stats_revenue AS
SELECT 
    date_trunc('day', issue_datetime)::date AS report_date,
    COUNT(id) AS contracts_count,
    COALESCE(SUM(total_amount), 0) AS total_revenue
FROM rental_contract
WHERE status IN ('RETURNED', 'CLOSED')
GROUP BY 1;
