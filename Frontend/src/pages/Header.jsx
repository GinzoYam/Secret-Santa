import { Link } from 'react-router-dom';

function Header() {
  const userName = localStorage.getItem('user_name') || 'Б';
  const userInitial = userName.charAt(0).toUpperCase();

  return (
    <header className="app-header">
      <Link to="/" className="header-logo-link">
        <h1>ТАЙНЫЙ САНТА</h1>
      </Link>
      <nav>
        <Link to="/create-room" className="nav-link">Создать комнату</Link>
        <div className="room-account" title={userName}>
          <span>{userInitial}</span>
        </div>
      </nav>
    </header>
  );
}

export default Header;