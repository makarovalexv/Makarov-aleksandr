// ===== Данные экрана приёмки =====
let activeContracts = [];
let selectedReturnContract = null;
let returnCondition = 'good'; // 'good' или 'broken'
let extendAddedHours = 0;
let extendAddedCost = 0;

// ===== Загрузка активных договоров =====
async function loadActiveContracts() {
    try {
        const contracts = await api.getContracts();
        // Фильтруем только активные
        activeContracts = contracts.filter(c => 
            c.status === 'ACTIVE' || c.status === 'EXTENDED'
        );
        
        const select = document.getElementById('returnContractSelect');
        select.innerHTML = '<option value="">— Выберите договор —</option>' +
            activeContracts.map(c => {
                const clientName = c.client_name || `Клиент #${c.client_id}`;
                const invName = c.inventory_name || `Инвентарь #${c.inventory_id}`;
                return `<option value="${c.id}">№ ${c.contract_number} — ${invName} (${clientName})</option>`;
            }).join('');
    } catch (err) {
        console.error('Ошибка загрузки договоров:', err);
    }
}

// ===== Выбор договора =====
async function onReturnContractChange() {
    const id = parseInt(document.getElementById('returnContractSelect').value);
    const infoBlock = document.getElementById('returnContractInfo');
    
    if (!id) {
        selectedReturnContract = null;
        infoBlock.classList.add('hidden');
        return;
    }
    
    selectedReturnContract = activeContracts.find(c => c.id === id);
    if (!selectedReturnContract) return;
    
    // Заполняем информацию
    document.getElementById('returnInventoryName').textContent = 
        `${selectedReturnContract.inventory_name || 'Инвентарь'} (${selectedReturnContract.inventory_number || ''})`;
    document.getElementById('returnClientName').textContent = 
        `${selectedReturnContract.client_name || '—'} (${selectedReturnContract.client_phone || ''})`;
    document.getElementById('returnPlannedDate').textContent = 
        formatDate(selectedReturnContract.planned_return_datetime);
    
    // Устанавливаем текущее время как фактический возврат
    const now = new Date();
    document.getElementById('returnActualDate').textContent = formatDate(now);
    
    // Проверяем просрочку
    const planned = new Date(selectedReturnContract.planned_return_datetime);
    const diffMs = now - planned;
    const overdueBadge = document.getElementById('returnOverdueBadge');
    
    if (diffMs > 0) {
        const overdueHours = Math.ceil(diffMs / (1000 * 60 * 60));
        document.getElementById('returnOverdueHours').textContent = overdueHours;
        overdueBadge.classList.remove('hidden');
    } else {
        overdueBadge.classList.add('hidden');
    }
    
    // Сброс состояния
    document.querySelector('input[name="condition"][value="good"]').checked = true;
    document.getElementById('damageAmount').value = 0;
    extendAddedHours = 0;
    extendAddedCost = 0;
    document.getElementById('extendHours').value = 3;
    document.getElementById('extendSuccess').classList.add('hidden');
    document.getElementById('retExtendRow').classList.add('hidden');
    
    infoBlock.classList.remove('hidden');
    recalculateReturn();
}

// ===== Изменение состояния инвентаря =====
function onConditionChange() {
    const selected = document.querySelector('input[name="condition"]:checked').value;
    returnCondition = selected;
    
    const damageBlock = document.getElementById('damageInputBlock');
    if (selected === 'broken') {
        damageBlock.classList.remove('hidden');
    } else {
        damageBlock.classList.add('hidden');
        document.getElementById('damageAmount').value = 0;
    }
    recalculateReturn();
}

// ===== Изменение часов продления =====
function onExtendChange() {
    if (!selectedReturnContract) return;
    
    const hours = parseInt(document.getElementById('extendHours').value) || 0;
    const hourlyRate = parseFloat(selectedReturnContract.inventory_hourly_rate || 0);
    const cost = hours * hourlyRate;
    
    document.querySelector('#extendCost strong').textContent = formatMoney(cost);
}

// ===== Продление договора =====
async function extendContract() {
    if (!selectedReturnContract) {
        alert('Сначала выберите договор');
        return;
    }
    
    const hours = parseInt(document.getElementById('extendHours').value) || 0;
    if (hours <= 0) {
        alert('Укажите количество часов');
        return;
    }
    
    if (!confirm(`Продлить договор на ${hours} часов?`)) return;
    
    try {
        // Вызываем API продления (если есть такой эндпоинт)
        // Если нет — просто обновляем локально для демонстрации
        const hourlyRate = parseFloat(selectedReturnContract.inventory_hourly_rate || 0);
        const cost = hours * hourlyRate;
        
        extendAddedHours += hours;
        extendAddedCost += cost;
        
        // Обновляем UI
        document.getElementById('extendHoursAdded').textContent = extendAddedHours;
        
        const planned = new Date(selectedReturnContract.planned_return_datetime);
        const newPlanned = new Date(planned.getTime() + extendAddedHours * 60 * 60 * 1000);
        document.getElementById('extendNewDate').textContent = formatDate(newPlanned);
        document.getElementById('extendSuccess').classList.remove('hidden');
        
        recalculateReturn();
        
        alert(`✅ Договор продлён на ${hours} часов. Доплата: ${formatMoney(cost)}`);
    } catch (err) {
        alert('Ошибка продления: ' + err.message);
    }
}

// ===== Пересчёт итогового возврата =====
function recalculateReturn() {
    if (!selectedReturnContract) return;
    
    const deposit = parseFloat(selectedReturnContract.deposit_amount || 0);
    const hourlyRate = parseFloat(selectedReturnContract.inventory_hourly_rate || 0);
    const dailyRate = parseFloat(selectedReturnContract.inventory_daily_rate || 0);
    
    // Просрочка
    const now = new Date();
    const planned = new Date(selectedReturnContract.planned_return_datetime);
    const diffMs = now - planned;
    let overdueFine = 0;
    let overdueHours = 0;
    
    if (diffMs > 0) {
        overdueHours = Math.ceil(diffMs / (1000 * 60 * 60));
        // Штраф = часы * тариф * 1.5
        overdueFine = overdueHours * hourlyRate * 1.5;
    }
    
    // Удержание за повреждение
    const damageAmount = returnCondition === 'broken' 
        ? parseFloat(document.getElementById('damageAmount').value) || 0 
        : 0;
    
    // Итоговые расчёты
    const totalDeductions = overdueFine + damageAmount;
    const returnAmount = Math.max(0, deposit - totalDeductions);
    const clientPays = Math.max(0, totalDeductions - deposit);
    
    // Обновляем UI
    document.getElementById('retDeposit').textContent = formatMoney(deposit);
    
    const overdueRow = document.getElementById('retOverdueRow');
    if (overdueHours > 0) {
        document.getElementById('retOverdueDetail').textContent = `${overdueHours} ч × ${hourlyRate} ₽ × 1.5`;
        document.getElementById('retOverdueFine').textContent = formatMoney(overdueFine);
        overdueRow.classList.remove('hidden');
    } else {
        overdueRow.classList.add('hidden');
    }
    
    const damageRow = document.getElementById('retDamageRow');
    if (damageAmount > 0) {
        document.getElementById('retDamageAmount').textContent = formatMoney(damageAmount);
        damageRow.classList.remove('hidden');
    } else {
        damageRow.classList.add('hidden');
    }
    
    const extendRow = document.getElementById('retExtendRow');
    if (extendAddedCost > 0) {
        document.getElementById('retExtendAmount').textContent = formatMoney(extendAddedCost);
        extendRow.classList.remove('hidden');
    } else {
        extendRow.classList.add('hidden');
    }
    
    document.getElementById('retTotalReturn').textContent = formatMoney(returnAmount);
    document.getElementById('retClientPays').textContent = formatMoney(clientPays);
}

// ===== Завершение возврата =====
async function completeReturn() {
    if (!selectedReturnContract) {
        alert('Выберите договор');
        return;
    }
    
    const damageAmount = returnCondition === 'broken' 
        ? parseFloat(document.getElementById('damageAmount').value) || 0 
        : 0;
    
    const notes = returnCondition === 'broken' 
        ? `Выявлена поломка. Удержание за ремонт: ${formatMoney(damageAmount)}` 
        : 'Инвентарь возвращён в исправном состоянии';
    
    if (!confirm('Завершить договор и принять инвентарь?')) return;
    
    try {
        const result = await api.returnContract(selectedReturnContract.id, {
            actual_return_datetime: new Date().toISOString(),
            damage_amount: damageAmount,
            notes: notes
        });
        
        alert(`✅ Договор завершён!\nЗалог к возврату: ${document.getElementById('retTotalReturn').textContent}`);
        
        // Сброс формы
        document.getElementById('returnContractSelect').value = '';
        document.getElementById('returnContractInfo').classList.add('hidden');
        selectedReturnContract = null;
        extendAddedHours = 0;
        extendAddedCost = 0;
        
        // Перезагрузка
        loadActiveContracts();
    } catch (err) {
        alert('Ошибка: ' + err.message);
    }
}

// ===== Скачивание акта возврата =====
function downloadReturnAct() {
    if (!selectedReturnContract) {
        alert('Сначала выберите договор');
        return;
    }
    window.open(`/api/reports/act/${selectedReturnContract.id}`, '_blank');
}

// ===== Инициализация =====
document.addEventListener('DOMContentLoaded', loadActiveContracts);