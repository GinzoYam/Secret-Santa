const BASE_URL = 'http://localhost:5000/api';

const getToken = () => localStorage.getItem('token');

async function request(endpoint, options = {}) {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.error || 'Ошибка запроса');
  }

  return data;
}

// --- Авторизация ---
export const login = (email, password) =>
  request('/login', { method: 'POST', body: JSON.stringify({ email, password }) });

export const register = (email, password, name) =>
  request('/register', { method: 'POST', body: JSON.stringify({ email, password, name }) });

// --- Профиль ---
export const getProfile = () => request('/profile');
export const updateProfile = (name) =>
  request('/profile', { method: 'PUT', body: JSON.stringify({ name }) });

// --- Вишлист ---
export const getWishlist = () => request('/wishlist');
export const addWishlistItem = (item) =>
  request('/wishlist', { method: 'POST', body: JSON.stringify(item) });
export const updateWishlistItem = (id, item) =>
  request(`/wishlist/${id}`, { method: 'PUT', body: JSON.stringify(item) });
export const deleteWishlistItem = (id) =>
  request(`/wishlist/${id}`, { method: 'DELETE' });

// --- Комнаты ---
export const createRoom = (roomData) =>
  request('/rooms', { method: 'POST', body: JSON.stringify(roomData) });
export const getRoom = (id) => request(`/rooms/${id}`);
export const getParticipants = (id) => request(`/rooms/${id}/users`);
export const addParticipant = (id, participantData) =>
  request(`/rooms/${id}/users`, { method: 'POST', body: JSON.stringify(participantData) });
export const shuffleRoom = (id) =>
  request(`/rooms/${id}/shuffle`, { method: 'POST' });
export const getRoomResult = (id, email) =>
  request(`/rooms/${id}/result`, { method: 'POST', body: JSON.stringify({ email }) });
export const getAdminResults = (id, adminCode) =>
  request(`/rooms/${id}/results`, { method: 'POST', body: JSON.stringify({ admin_code: adminCode }) });
export const updateShowResults = (id, adminCode, showResults) =>
  request(`/rooms/${id}/results/settings`, {
    method: 'PUT',
    body: JSON.stringify({ admin_code: adminCode, show_results: showResults }),
  });
export const getRoomByCode = (code) =>
  request(`/rooms/by-code/${encodeURIComponent(code.trim().toUpperCase())}`);

// --- НОВЫЕ ФУНКЦИИ ---
export const getMyGames = () => request('/my-games');
export const leaveRoom = (id) => request(`/rooms/${id}/leave`, { method: 'POST' });
export const finishRoom = (id) => request(`/rooms/${id}/finish`, { method: 'POST' });