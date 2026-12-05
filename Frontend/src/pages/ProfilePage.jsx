import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import './ProfilePage.css';

const EditIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
  </svg>
);

const TrashIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="3 6 5 6 21 6"></polyline>
    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
  </svg>
);

const GiftIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="8" width="18" height="4" rx="1"></rect>
    <path d="M12 8v13"></path>
    <path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"></path>
    <path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"></path>
  </svg>
);

function ProfilePage() {
  const [profile, setProfile] = useState({ name: '', email: '' });
  const [wishlist, setWishlist] = useState([]);
  const [myGames, setMyGames] = useState([]);
  const [filterStatus, setFilterStatus] = useState('all');
  const [loading, setLoading] = useState(true);
  
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null); 
  const [formData, setFormData] = useState({
    title: '',
    url: '',
    price: '',
    rating: 1,
    comment: ''
  });

  const navigate = useNavigate();
  const token = localStorage.getItem('token');

  useEffect(() => {
    if (!token) {
      navigate('/login');
      return;
    }

    // Загрузка игр из localStorage
    const savedGames = JSON.parse(localStorage.getItem('my_games') || '[]');
    setMyGames(savedGames);

    const fetchData = async () => {
      try {
        const profileRes = await fetch('http://localhost:5000/api/profile', {
          headers: { 'Authorization': `Bearer ${token}` },
        });
        const profileData = await profileRes.json();
        if (profileRes.ok && profileData.success) setProfile(profileData.data);

        const wishRes = await fetch('http://localhost:5000/api/wishlist', {
          headers: { 'Authorization': `Bearer ${token}` },
        });
        const wishData = await wishRes.json();
        if (wishRes.ok && wishData.success) setWishlist(wishData.data);

      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [token, navigate]);

  const handleOpenAdd = () => {
    setEditingItem(null);
    setFormData({ title: '', url: '', price: '', rating: 1, comment: '' });
    setIsModalOpen(true);
  };

  const handleOpenEdit = (item) => {
    setEditingItem(item);
    setFormData({
      title: item.title || '',
      url: item.url || '',
      price: item.price || '',
      rating: item.rating || 1,
      comment: item.description || ''
    });
    setIsModalOpen(true);
  };

  const handleSaveGift = async (e) => {
    e.preventDefault();
    const payload = {
      title: formData.title,
      url: formData.url || undefined,
      description: formData.comment || undefined,
      price: formData.price ? Number(formData.price) : undefined,
      rating: formData.rating
    };

    try {
      let response;
      if (editingItem) {
        response = await fetch(`http://localhost:5000/api/wishlist/${editingItem.id}`, {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
          body: JSON.stringify(payload),
        });
      } else {
        response = await fetch('http://localhost:5000/api/wishlist', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
          body: JSON.stringify(payload),
        });
      }

      const result = await response.json();
      if (response.ok && result.success) {
        if (editingItem) {
          setWishlist(wishlist.map(item => item.id === editingItem.id ? result.data : item));
        } else {
          setWishlist([...wishlist, result.data]);
        }
        setIsModalOpen(false);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleDeleteGift = async (itemId) => {
    if (!window.confirm('Удалить этот подарок?')) return;
    try {
      const response = await fetch(`http://localhost:5000/api/wishlist/${itemId}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (response.ok) {
        setWishlist(wishlist.filter((item) => item.id !== itemId));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user_name');
    navigate('/');
  };

  // Фильтрация игр
  const filteredGames = myGames.filter(game => {
    if (filterStatus === 'all') return true;
    return game.status === filterStatus;
  });

  if (loading) return <div className="profile-loading">Загрузка...</div>;

  return (
    <div className="profile-page">
      
      <header className="profile-top-header">
        <div className="logo-container">
          <img src="/logo.png" alt="Логотип" className="logo-img" />
        </div>
        <nav className="header-nav">
          <button onClick={() => navigate('/create-room')} className="header-btn btn-green">Создать игру</button>
          <button onClick={handleLogout} className="header-btn btn-red">Выйти</button>
          <div className="user-avatar">{profile.name ? profile.name.charAt(0).toUpperCase() : 'A'}</div>
        </nav>
      </header>

      <div className="profile-container">
        
        <div className="profile-info-card">
          <div className="profile-avatar-large">
            {profile.name ? profile.name.charAt(0).toUpperCase() : 'A'}
          </div>
          <div className="profile-details">
            <h2>{profile.name || 'Имя пользователя'}</h2>
            <p>{profile.email || 'email@example.com'}</p>
          </div>
        </div>

        {/* Секция "Мои игры" */}
        <div className="section-header">
          <h3>Мои игры</h3>
          <select 
            className="filter-select" 
            value={filterStatus} 
            onChange={(e) => setFilterStatus(e.target.value)}
          >
            <option value="all">Все игры</option>
            <option value="active">Активные</option>
            <option value="finished">Завершённые</option>
          </select>
        </div>
        
        <div className="games-white-box">
          {filteredGames.length === 0 ? (
            <p className="empty-games">У вас пока нет игр. Создайте первую!</p>
          ) : (
            <div className="games-grid">
              {filteredGames.map(game => (
                <div className="game-card" key={game.id}>
                  <div className="game-card-top">
                    <h4>Название комнаты: {game.title}</h4>
                    <span className={`status-badge ${game.status}`}>
                      {game.status === 'active' ? '● Активная игра' : '✕ Завершённая игра'}
                    </span>
                  </div>
                  <div className="game-card-info">
                    <p>Участников: {game.participants || 0}</p>
                    <p>Бюджет: {game.budget}</p>
                    <p>Дата: {game.date}</p>
                    <p>Мой партнёр: {game.partner || '-'}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Секция "Мой вишлист" */}
        <div className="section-header">
          <h3>Мой вишлист</h3>
          <button className="add-wish-btn" onClick={handleOpenAdd}>Добавить подарок +</button>
        </div>
        
        <div className="wishlist-box">
          {wishlist.length === 0 ? (
            <p className="empty-wishlist">У вас пока нет подарков в вишлисте.</p>
          ) : (
            wishlist.map((item) => (
              <div className="wish-item-card" key={item.id}>
                <div className="wish-icon-box">
                  <GiftIcon />
                </div>
                <div className="wish-text-info">
                  <h4>Название: {item.title}</h4>
                  <p>Ссылка: {item.url || 'Не указана'}</p>
                  <p>Стоимость: {item.price || 'Не указана'} ₽</p>
                  <p>Желательность: {item.rating ? '★'.repeat(item.rating) : 'Не указана'}</p>
                  <p>Комментарий: {item.description || '-'}</p>
                </div>
                <div className="wish-actions">
                  <button className="icon-btn" onClick={() => handleOpenEdit(item)}><EditIcon /></button>
                  <button className="icon-btn delete" onClick={() => handleDeleteGift(item.id)}><TrashIcon /></button>
                </div>
              </div>
            ))
          )}
        </div>

      </div>

            {/* Модальное окно */}
      {isModalOpen && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h2>{editingItem ? 'Изменение подарка' : 'Добавление подарка'}</h2>
              <button className="modal-close-btn" onClick={() => setIsModalOpen(false)}>✕</button>
            </div>
            
            <form onSubmit={handleSaveGift} className="modal-form">
              <div className="modal-top-row">
                {/* Левая колонка: Иконка */}
                <div className="modal-gift-icon">
                  <GiftIcon />
                </div>

                {/* Правая колонка: Поля */}
                <div className="modal-inputs-grid">
                  <div className="input-group">
                    <label>Название подарка *</label>
                    <input 
                      type="text" 
                      placeholder="Например: духи" 
                      value={formData.title}
                      onChange={(e) => setFormData({...formData, title: e.target.value})}
                      required 
                    />
                  </div>
                  <div className="input-group">
                    <label>Ссылка на товар *</label>
                    <input 
                      type="url" 
                      placeholder="Например: walberis.com/duhi" 
                      value={formData.url}
                      onChange={(e) => setFormData({...formData, url: e.target.value})}
                    />
                  </div>
                  <div className="input-group">
                    <label>Стоимость</label>
                    <div className="price-input-wrapper">
                      <input 
                        type="number" 
                        placeholder="650" 
                        value={formData.price}
                        onChange={(e) => setFormData({...formData, price: e.target.value})}
                      />
                      <span className="currency">₽</span>
                    </div>
                  </div>
                  <div className="input-group">
                    <label>Степень желанности</label>
                    <div className="rating-wrapper">
                      <div className="stars">
                        {[1, 2, 3].map(star => (
                          <span 
                            key={star} 
                            className={`star ${star <= formData.rating ? 'active' : ''}`}
                            onClick={() => setFormData({...formData, rating: star})}
                          >
                            ★
                          </span>
                        ))}
                      </div>
                      <span className="rating-text">
                        {formData.rating === 1 ? '- желанный подарок' : formData.rating === 2 ? '- очень желанный' : '- подарок мечты'}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="modal-bottom-row">
                <div className="input-group full-width">
                  <label>Комментарий</label>
                  <textarea 
                    placeholder="..." 
                    value={formData.comment}
                    onChange={(e) => setFormData({...formData, comment: e.target.value})}
                  />
                </div>
              </div>

              <button type="submit" className="save-gift-btn">
                {editingItem ? 'Сохранить изменения' : 'Создать подарок'}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default ProfilePage;