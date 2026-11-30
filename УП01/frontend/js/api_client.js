// ===== API клиент для работы с сервером =====
const API_BASE = '/api';

const api = {
    // Универсальный метод для запросов
    async request(method, url, body = null) {
        const opts = { method, headers: { 'Content-Type': 'application/json' } };
        if (body) opts.body = JSON.stringify(body);
        
        const res = await fetch(url, opts);
        if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(err.detail || 'Ошибка сервера');
        }
        const text = await res.text();
        return text ? JSON.parse(text) : null;
    },

    // ===== Инвентарь =====
    getInventory: (status) => {
        const url = status && status !== 'all' 
            ? `${API_BASE}/inventory/?status=${status}` 
            : `${API_BASE}/inventory/`;
        return api.request('GET', url);
    },
    createInventory: (data) => api.request('POST', `${API_BASE}/inventory/`, data),
    updateInventory: (id, data) => api.request('PUT', `${API_BASE}/inventory/${id}`, data),
    deleteInventory: (id) => api.request('DELETE', `${API_BASE}/inventory/${id}`),

    // ===== Клиенты =====
    getClients: () => api.request('GET', `${API_BASE}/clients/`),
    createClient: (data) => api.request('POST', `${API_BASE}/clients/`, data),
    updateClient: (id, data) => api.request('PUT', `${API_BASE}/clients/${id}`, data),
    deleteClient: (id) => api.request('DELETE', `${API_BASE}/clients/${id}`),

    // ===== Договоры =====
    getContracts: () => api.request('GET', `${API_BASE}/contracts/`),
    createContract: (data) => api.request('POST', `${API_BASE}/contracts/`, data),
    returnContract: (id, data) => api.request('PUT', `${API_BASE}/contracts/${id}/return`, data),
    cancelContract: (id) => api.request('DELETE', `${API_BASE}/contracts/${id}`),

    // ===== Отчёты =====
    downloadReport: (type, params = {}) => {
        const query = new URLSearchParams(params).toString();
        window.open(`${API_BASE}/reports/${type}?${query}`, '_blank');
    },
};

// ===== Вспомогательные функции =====

// Форматирование денег
function formatMoney(n) {
    return new Intl.NumberFormat('ru-RU').format(n) + ' ₽';
}

// Форматирование даты
function formatDate(dt) {
    if (!dt) return '—';
    const d = new Date(dt);
    return d.toLocaleString('ru-RU', { 
        day: '2-digit', 
        month: '2-digit', 
        year: 'numeric', 
        hour: '2-digit', 
        minute: '2-digit' 
    });
}

// Показ сообщений
function showMsg(text, type = 'success') {
    alert(text); // Можно заменить на toast-уведомления
}

// ===== Навигация между секциями =====
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const section = item.dataset.section;
            
            // Переключаем активный пункт меню
            document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
            item.classList.add('active');
            
            // Переключаем секции
            document.querySelectorAll('.content-section').forEach(s => s.classList.remove('active'));
            document.getElementById(section + '-section').classList.add('active');
        });
    });
});