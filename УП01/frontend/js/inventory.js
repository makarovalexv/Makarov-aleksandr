let allInventory = [];
let currentFilter = 'all';

async function loadInventory() {
    try {
        allInventory = await api.getInventory();
        renderInventory();
        updateCounts();
    } catch (err) {
        document.getElementById('inventoryTable').innerHTML = 
            `<tr><td colspan="7" class="text-center text-danger">Ошибка загрузки: ${err.message}</td></tr>`;
        console.error(err);
    }
}

function renderInventory() {
    const tbody = document.getElementById('inventoryTable');
    const search = document.getElementById('inventorySearch').value.toLowerCase();
    
    let filtered = allInventory.filter(item => {
        const matchFilter = currentFilter === 'all' || item.current_status === currentFilter;
        const matchSearch = !search || 
            item.name.toLowerCase().includes(search) || 
            item.inventory_number.toLowerCase().includes(search);
        return matchFilter && matchSearch;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted">Ничего не найдено</td></tr>';
        return;
    }

    tbody.innerHTML = filtered.map(item => `
        <tr>
            <td><strong>${item.inventory_number}</strong></td>
            <td>${item.name}</td>
            <td>${item.category}</td>
            <td>${formatMoney(item.hourly_rate)} / ${formatMoney(item.daily_rate)}</td>
            <td>${formatMoney(item.deposit_amount)}</td>
            <td><span class="status-badge status-${item.current_status}">${statusLabel(item.current_status)}</span></td>
            <td>
                <button class="action-btn" onclick="editInventory(${item.id})">Ред.</button>
                <button class="action-btn danger" onclick="deleteInventory(${item.id})">Уд.</button>
            </td>
        </tr>
    `).join('');
}

function statusLabel(s) {
    const map = {
        'AVAILABLE': 'В наличии',
        'RENTED': 'В прокате',
        'MAINTENANCE': 'На ТО',
        'BROKEN': 'Сломан',
        'RETIRED': 'Списан'
    };
    return map[s] || s;
}

function updateCounts() {
    document.getElementById('count-all').textContent = allInventory.length;
    document.getElementById('count-available').textContent = allInventory.filter(i => i.current_status === 'AVAILABLE').length;
    document.getElementById('count-rented').textContent = allInventory.filter(i => i.current_status === 'RENTED').length;
    document.getElementById('count-maintenance').textContent = allInventory.filter(i => i.current_status === 'MAINTENANCE').length;
}

function setFilter(filter, btn) {
    currentFilter = filter;
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    renderInventory();
}

function filterInventory() {
    renderInventory();
}

function showAddInventoryModal() {
    document.getElementById('inventoryForm').reset();
    new bootstrap.Modal(document.getElementById('inventoryModal')).show();
}

async function saveInventory() {
    const form = document.getElementById('inventoryForm');
    const data = {
        name: form.name.value,
        category: form.category.value,
        inventory_number: form.inventory_number.value,
        deposit_amount: parseFloat(form.deposit_amount.value),
        hourly_rate: parseFloat(form.hourly_rate.value),
        daily_rate: parseFloat(form.daily_rate.value),
    };
    try {
        await api.createInventory(data);
        bootstrap.Modal.getInstance(document.getElementById('inventoryModal')).hide();
        showMsg('Инвентарь добавлен');
        loadInventory();
    } catch (err) {
        alert('Ошибка: ' + err.message);
    }
}

async function deleteInventory(id) {
    if (!confirm('Списать инвентарь?')) return;
    try {
        await api.deleteInventory(id);
        showMsg('Инвентарь списан');
        loadInventory();
    } catch (err) {
        alert('Ошибка: ' + err.message);
    }
}

function showImportModal() {
    // Сбрасываем предыдущие результаты
    const fileInput = document.getElementById('importFile');
    const resultDiv = document.getElementById('importResult');
    
    if (fileInput) fileInput.value = '';
    if (resultDiv) {
        resultDiv.classList.add('hidden');
        resultDiv.className = 'hidden';
    }
    
    // Открываем модальное окно
    const modal = new bootstrap.Modal(document.getElementById('importModal'));
    modal.show();
}

// Загрузка при старте
document.addEventListener('DOMContentLoaded', loadInventory);
// ===== Импорт инвентаря из Excel =====
function showImportModal() {
    // Сбрасываем предыдущие результаты
    document.getElementById('importFile').value = '';
    document.getElementById('importResult').classList.add('hidden');
    document.getElementById('importResult').className = 'hidden';
    
    const modal = new bootstrap.Modal(document.getElementById('importModal'));
    modal.show();
}

async function importInventory() {
    const fileInput = document.getElementById('importFile');
    const resultDiv = document.getElementById('importResult');
    const btnImport = document.getElementById('btnImport');
    
    if (!fileInput.files || fileInput.files.length === 0) {
        alert('Выберите файл');
        return;
    }
    
    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append('file', file);
    
    // Блокируем кнопку
    btnImport.disabled = true;
    btnImport.textContent = 'Импорт...';
    
    try {
        const response = await fetch('/api/inventory/import', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Ошибка импорта');
        }
        
        const result = await response.json();
        
        // Показываем результат
        resultDiv.classList.remove('hidden');
        
        if (result.errors && result.errors.length > 0) {
            resultDiv.className = 'alert alert-warning mt-3';
            resultDiv.innerHTML = `
                <strong>Импорт завершён с ошибками</strong><br>
                Успешно импортировано: <strong>${result.imported}</strong> из ${result.total}<br>
                <hr>
                <strong>Ошибки:</strong>
                <ul class="mb-0">
                    ${result.errors.map(e => `<li>${e}</li>`).join('')}
                </ul>
            `;
        } else {
            resultDiv.className = 'alert alert-success mt-3';
            resultDiv.innerHTML = `
                <strong>✅ Импорт завершён успешно!</strong><br>
                Импортировано записей: <strong>${result.imported}</strong> из ${result.total}
            `;
        }
        
        // Обновляем список инвентаря
        await loadInventory();
        
    } catch (err) {
        resultDiv.classList.remove('hidden');
        resultDiv.className = 'alert alert-danger mt-3';
        resultDiv.innerHTML = `<strong>❌ Ошибка:</strong> ${err.message}`;
    } finally {
        btnImport.disabled = false;
        btnImport.textContent = 'Импортировать';
    }
}