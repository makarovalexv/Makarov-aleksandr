// ===== Данные формы =====
let selectedClient = null;
let selectedInventory = null;
let currentTariff = 'hourly'; // 'hourly' или 'daily'
let lastCreatedContractId = null;

// ===== Загрузка справочников =====
async function loadContractClients() {
    try {
        const clients = await api.getClients();
        const select = document.getElementById('contractClient');
        select.innerHTML = '<option value="">— Выберите клиента —</option>' +
            clients.map(c => `<option value="${c.id}">${c.full_name} • ${c.phone} • Паспорт ${c.passport_data}</option>`).join('');
    } catch (err) {
        console.error('Ошибка загрузки клиентов:', err);
    }
}

async function loadContractInventory() {
    try {
        const items = await api.getInventory('AVAILABLE');
        const select = document.getElementById('contractInventory');
        select.innerHTML = '<option value="">— Выберите инвентарь —</option>' +
            items.map(i => `<option value="${i.id}">[${i.inventory_number}] ${i.name} (${i.category}) — ${formatMoney(i.hourly_rate)}/час | ${formatMoney(i.daily_rate)}/сут</option>`).join('');
    } catch (err) {
        console.error('Ошибка загрузки инвентаря:', err);
    }
}

// ===== Обработчики выбора =====
function onClientChange() {
    const id = parseInt(document.getElementById('contractClient').value);
    const badge = document.getElementById('clientBadge');
    
    if (!id) {
        selectedClient = null;
        badge.classList.add('hidden');
        recalculate();
        return;
    }
    
    // Находим клиента в загруженных данных (сохраняем глобально при загрузке)
    selectedClient = window._clientsCache?.find(c => c.id === id);
    
    if (selectedClient && selectedClient.is_regular) {
        document.getElementById('clientDiscount').textContent = selectedClient.discount_percent;
        badge.classList.remove('hidden');
    } else {
        badge.classList.add('hidden');
    }
    recalculate();
}

function onInventoryChange() {
    const id = parseInt(document.getElementById('contractInventory').value);
    const info = document.getElementById('inventoryInfo');
    
    if (!id) {
        selectedInventory = null;
        info.classList.add('hidden');
        document.getElementById('hourlyRate').textContent = '0';
        document.getElementById('dailyRate').textContent = '0';
        recalculate();
        return;
    }
    
    selectedInventory = window._inventoryCache?.find(i => i.id === id);
    
    if (selectedInventory) {
        document.getElementById('hourlyRate').textContent = selectedInventory.hourly_rate;
        document.getElementById('dailyRate').textContent = selectedInventory.daily_rate;
        info.innerHTML = `<strong>[${selectedInventory.inventory_number}]</strong> ${selectedInventory.name} (${formatMoney(selectedInventory.hourly_rate)}/час | ${formatMoney(selectedInventory.daily_rate)}/сут)`;
        info.classList.remove('hidden');
    }
    recalculate();
}

// ===== Переключение тарифа =====
function setTariff(type) {
    currentTariff = type;
    document.querySelectorAll('.tariff-btn').forEach(b => b.classList.remove('active'));
    document.querySelector(`.tariff-btn[data-type="${type}"]`).classList.add('active');
    recalculate();
}

// ===== Расчёт стоимости =====
function recalculate() {
    const issueEl = document.getElementById('issueDatetime');
    const plannedEl = document.getElementById('plannedReturn');
    
    if (!selectedInventory || !issueEl.value || !plannedEl.value) {
        resetCalc();
        return;
    }
    
    const issue = new Date(issueEl.value);
    const planned = new Date(plannedEl.value);
    
    if (planned <= issue) {
        document.getElementById('durationLabel').textContent = '⚠ Дата возврата должна быть позже даты выдачи';
        resetCalc();
        return;
    }
    
    const diffMs = planned - issue;
    const diffHours = diffMs / (1000 * 60 * 60);
    const diffDays = diffHours / 24;
    
    let durationText, units, rate;
    
    if (currentTariff === 'hourly') {
        units = Math.ceil(diffHours);
        if (units < 1) units = 1;
        rate = parseFloat(selectedInventory.hourly_rate);
        durationText = `${units} ${pluralizeHours(units)}`;
    } else {
        units = Math.ceil(diffDays);
        if (units < 1) units = 1;
        rate = parseFloat(selectedInventory.daily_rate);
        durationText = `${units} ${pluralizeDays(units)}`;
    }
    
    document.getElementById('durationLabel').textContent = `(${durationText})`;
    
    const baseAmount = units * rate;
    const tariffText = currentTariff === 'hourly' 
        ? `${rate} ₽/час` 
        : `${rate} ₽/сут`;
    
    // Скидка
    let discount = 0;
    const discountRow = document.getElementById('discountRow');
    if (selectedClient && selectedClient.is_regular && selectedClient.discount_percent > 0) {
        discount = baseAmount * selectedClient.discount_percent / 100;
        document.getElementById('discountPercent').textContent = selectedClient.discount_percent;
        document.getElementById('calcDiscount').textContent = `-${formatMoney(discount)}`;
        discountRow.classList.remove('hidden');
    } else {
        discountRow.classList.add('hidden');
    }
    
    const total = baseAmount - discount;
    
    // Обновляем UI
    document.getElementById('calcTariff').textContent = tariffText;
    document.getElementById('calcDuration').textContent = durationText;
    document.getElementById('calcBase').textContent = formatMoney(baseAmount);
    document.getElementById('calcTotal').textContent = formatMoney(total);
    document.getElementById('calcDeposit').textContent = formatMoney(selectedInventory.deposit_amount);
}

function resetCalc() {
    document.getElementById('calcTariff').textContent = '—';
    document.getElementById('calcDuration').textContent = '—';
    document.getElementById('calcBase').textContent = '—';
    document.getElementById('calcDiscount').textContent = '—';
    document.getElementById('calcTotal').textContent = '0 ₽';
    document.getElementById('calcDeposit').textContent = '—';
    document.getElementById('discountRow').classList.add('hidden');
    document.getElementById('durationLabel').textContent = '—';
}

// ===== Склонение слов =====
function pluralizeHours(n) {
    const last2 = n % 100;
    const last1 = n % 10;
    if (last2 >= 11 && last2 <= 19) return 'часов';
    if (last1 === 1) return 'час';
    if (last1 >= 2 && last1 <= 4) return 'часа';
    return 'часов';
}

function pluralizeDays(n) {
    const last2 = n % 100;
    const last1 = n % 10;
    if (last2 >= 11 && last2 <= 19) return 'суток';
    if (last1 === 1) return 'сутки';
    if (last1 >= 2 && last1 <= 4) return 'суток';
    return 'суток';
}

// ===== Установка дат по умолчанию =====
function setDefaultDates() {
    const now = new Date();
    const issue = toLocalDatetimeString(now);
    const planned = toLocalDatetimeString(new Date(now.getTime() + 4 * 60 * 60 * 1000)); // +4 часа
    
    document.getElementById('issueDatetime').value = issue;
    document.getElementById('plannedReturn').value = planned;
}

function toLocalDatetimeString(date) {
    const pad = n => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth()+1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

// ===== Генерация номера договора =====
function generateContractNumber() {
    const now = new Date();
    const year = now.getFullYear();
    const num = Math.floor(Math.random() * 900) + 100; // случайный 3-значный номер
    document.getElementById('contractNumber').textContent = `${year}-${num}`;
}

// ===== Отправка договора =====
async function submitContract() {
    if (!selectedClient) { alert('Выберите клиента'); return; }
    if (!selectedInventory) { alert('Выберите инвентарь'); return; }
    
    const issue = document.getElementById('issueDatetime').value;
    const planned = document.getElementById('plannedReturn').value;
    const notes = document.getElementById('conditionNotes').value;
    
    if (!issue || !planned) { alert('Укажите даты'); return; }
    
    if (!confirm('Оформить договор и выдать инвентарь?')) return;
    
    try {
        const result = await api.createContract({
            client_id: selectedClient.id,
            inventory_id: selectedInventory.id,
            issue_datetime: issue,
            planned_return_datetime: planned,
            notes: notes
        });
        
        lastCreatedContractId = result.id;
        alert(`✅ Договор ${result.contract_number} оформлен!\nИнвентарь выдан.`);
        
        // Сброс формы
        document.getElementById('contractClient').value = '';
        document.getElementById('contractInventory').value = '';
        document.getElementById('conditionNotes').value = '';
        selectedClient = null;
        selectedInventory = null;
        document.getElementById('clientBadge').classList.add('hidden');
        document.getElementById('inventoryInfo').classList.add('hidden');
        resetCalc();
        generateContractNumber();
        setDefaultDates();
        
        // Перезагрузить инвентарь (статус изменился)
        loadContractInventory();
    } catch (err) {
        alert('Ошибка: ' + err.message);
    }
}

// ===== Печатные формы =====
function downloadDocx() {
    if (!lastCreatedContractId) {
        alert('Сначала оформите договор');
        return;
    }
    window.open(`/api/reports/contract/${lastCreatedContractId}`, '_blank');
}

function downloadPdf() {
    if (!lastCreatedContractId) {
        alert('Сначала оформите договор');
        return;
    }
    window.open(`/api/reports/act/${lastCreatedContractId}`, '_blank');
}

// ===== Инициализация =====
document.addEventListener('DOMContentLoaded', async () => {
    await Promise.all([
        loadContractClients(),
        loadContractInventory()
    ]);
    
    // Сохраняем кэш для быстрого доступа
    try {
        window._clientsCache = await api.getClients();
        window._inventoryCache = await api.getInventory();
    } catch (e) {}
    
    setDefaultDates();
    generateContractNumber();
});