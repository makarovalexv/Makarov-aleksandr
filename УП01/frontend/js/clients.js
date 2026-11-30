// ===== Данные клиентов =====
let allClients = [];
let currentClientFilter = 'all';

// ===== Загрузка клиентов =====
async function loadClients() {
    try {
        allClients = await api.getClients();
        renderClients();
        updateClientStats();
    } catch (err) {
        console.error('Ошибка загрузки клиентов:', err);
        const tbody = document.getElementById('clientsTable');
        if (tbody) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Ошибка загрузки: ' + err.message + '</td></tr>';
        }
    }
}

// ===== Отображение таблицы =====
function renderClients() {
    const tbody = document.getElementById('clientsTable');
    if (!tbody) return;

    const searchEl = document.getElementById('clientSearch');
    const search = (searchEl ? searchEl.value : '').toLowerCase();

    let filtered = allClients.filter(c => {
        const matchFilter = currentClientFilter === 'all' ||
            (currentClientFilter === 'regular' && c.is_regular) ||
            (currentClientFilter === 'discount' && parseFloat(c.discount_percent) > 0) ||
            (currentClientFilter === 'no-discount' && parseFloat(c.discount_percent) === 0);

        const matchSearch = !search ||
            (c.full_name || '').toLowerCase().includes(search) ||
            (c.phone || '').toLowerCase().includes(search) ||
            (c.passport_data || '').toLowerCase().includes(search);

        return matchFilter && matchSearch;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted">Ничего не найдено</td></tr>';
        return;
    }

    tbody.innerHTML = filtered.map(c => {
        const statusBadge = c.is_regular
            ? '<span class="status-badge status-ACTIVE">Постоянный</span>'
            : '<span class="status-badge">Обычный</span>';
        const discountText = parseFloat(c.discount_percent) > 0
            ? `<strong>${c.discount_percent}%</strong>` : '—';
        const createdDate = c.created_at ? formatDate(c.created_at) : '—';

        return `
            <tr>
                <td><strong>${c.full_name}</strong></td>
                <td>${c.phone}</td>
                <td>${c.passport_data || '—'}</td>
                <td>${statusBadge}</td>
                <td>${discountText}</td>
                <td>${createdDate}</td>
                <td>
                    <button class="action-btn" onclick="editClient(${c.id})">Ред.</button>
                    <button class="action-btn danger" onclick="deleteClient(${c.id})">Уд.</button>
                </td>
            </tr>
        `;
    }).join('');
}

// ===== Статистика =====
function updateClientStats() {
    const total = allClients.length;
    const regular = allClients.filter(c => c.is_regular).length;
    const withDiscount = allClients.filter(c => parseFloat(c.discount_percent) > 0).length;
    const avgDiscount = total > 0
        ? (allClients.reduce((s, c) => s + parseFloat(c.discount_percent || 0), 0) / total).toFixed(1)
        : 0;

    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    set('stat-total-clients', total);
    set('stat-regular-clients', regular);
    set('stat-discount-clients', withDiscount);
    set('stat-avg-discount', avgDiscount + '%');
    set('count-all-clients', total);
    set('count-regular', regular);
    set('count-discount', withDiscount);
    set('count-no-discount', total - withDiscount);
}

// ===== Фильтры =====
function setClientFilter(filter, btn) {
    currentClientFilter = filter;
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
    renderClients();
}
function filterClients() { renderClients(); }

// ===== Открытие модалки добавления =====
function showAddClientModal() {
    document.getElementById('clientModalTitle').textContent = 'Добавить клиента';
    document.getElementById('clientId').value = '';
    document.getElementById('clientFullName').value = '';
    document.getElementById('clientPhone').value = '';
    document.getElementById('clientPassport').value = '';
    document.getElementById('clientIsRegular').checked = false;
    document.getElementById('clientDiscount').value = '0';

    const modalEl = document.getElementById('clientModal');
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();
}

// ===== Переключатель постоянного клиента =====
function onRegularChange() {
    const isRegular = document.getElementById('clientIsRegular').checked;
    if (isRegular && parseFloat(document.getElementById('clientDiscount').value) === 0) {
        document.getElementById('clientDiscount').value = '10';
    } else if (!isRegular) {
        document.getElementById('clientDiscount').value = '0';
    }
}

// ===== СОХРАНЕНИЕ КЛИЕНТА (главная функция) =====
async function saveClient() {
    console.log('=== saveClient запущена ===');

    // Проверяем, что api загружен
    if (typeof api === 'undefined') {
        alert('Ошибка: api_client.js не загружен');
        return;
    }

    // Читаем поля строго по id
    const idEl = document.getElementById('clientId');
    const nameEl = document.getElementById('clientFullName');
    const phoneEl = document.getElementById('clientPhone');
    const passportEl = document.getElementById('clientPassport');
    const regularEl = document.getElementById('clientIsRegular');
    const discountEl = document.getElementById('clientDiscount');

    // Защита от отсутствия полей в DOM
    if (!nameEl) { alert('Поле ФИО не найдено в форме'); console.error('clientFullName не найден'); return; }
    if (!phoneEl) { alert('Поле Телефон не найдено в форме'); console.error('clientPhone не найден'); return; }
    if (!passportEl) { alert('Поле Паспорт не найдено в форме'); console.error('clientPassport не найден'); return; }

    const id = idEl ? idEl.value : '';
    const fullName = nameEl.value.trim();
    const phone = phoneEl.value.trim();
    const passport = passportEl.value.trim();
    const isRegular = regularEl ? regularEl.checked : false;
    const discount = discountEl ? (parseFloat(discountEl.value) || 0) : 0;

    console.log('Данные из формы:', { id, fullName, phone, passport, isRegular, discount });

    // Валидация
    if (!fullName) { alert('Введите ФИО'); return; }
    if (!phone || phone.length < 10) { alert('Введите корректный телефон (мин. 10 символов)'); return; }
    if (!passport) { alert('Введите паспортные данные'); return; }
    if (discount < 0 || discount > 100) { alert('Скидка должна быть от 0 до 100'); return; }

    const data = {
        full_name: fullName,
        phone: phone,
        passport_data: passport,
        is_regular: isRegular,
        discount_percent: discount
    };

    try {
        if (id) {
            await api.updateClient(id, data);
            alert('✅ Клиент обновлён');
        } else {
            await api.createClient(data);
            alert('✅ Клиент добавлен');
        }

        // Закрываем модалку
        const modalEl = document.getElementById('clientModal');
        if (modalEl && typeof bootstrap !== 'undefined') {
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();
        }

        // Обновляем список
        await loadClients();
    } catch (err) {
        console.error('Ошибка сохранения:', err);
        alert('❌ Ошибка: ' + (err.message || err));
    }
}

// ===== Редактирование =====
function editClient(id) {
    const c = allClients.find(x => x.id === id);
    if (!c) return;
    document.getElementById('clientModalTitle').textContent = 'Редактировать клиента';
    document.getElementById('clientId').value = c.id;
    document.getElementById('clientFullName').value = c.full_name;
    document.getElementById('clientPhone').value = c.phone;
    document.getElementById('clientPassport').value = c.passport_data || '';
    document.getElementById('clientIsRegular').checked = c.is_regular;
    document.getElementById('clientDiscount').value = c.discount_percent || 0;
    bootstrap.Modal.getOrCreateInstance(document.getElementById('clientModal')).show();
}

// ===== Удаление =====
async function deleteClient(id) {
    const c = allClients.find(x => x.id === id);
    if (!c) return;
    if (!confirm(`Удалить клиента "${c.full_name}"?`)) return;
    try {
        await api.deleteClient(id);
        alert('Клиент удалён');
        loadClients();
    } catch (err) {
        alert('Ошибка: ' + err.message);
    }
}

// ===== Импорт (заглушка, если не реализован бэкенд) =====
function showImportClientsModal() {
    // Сбрасываем предыдущие результаты
    const fileInput = document.getElementById('importClientsFile');
    const resultDiv = document.getElementById('importClientsResult');
    
    if (fileInput) fileInput.value = '';
    if (resultDiv) {
        resultDiv.classList.add('hidden');
        resultDiv.className = 'hidden';
    }
    
    // Открываем модальное окно
    const modal = new bootstrap.Modal(document.getElementById('importClientsModal'));
    modal.show();
}