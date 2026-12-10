import { Link } from 'react-router-dom';
import './LandingPage.css';

function LandingPage() {
  const scrollToSection = (id) => {
    const element = document.getElementById(id);
    if (element) {
      element.scrollIntoView({ behavior: 'smooth' });
    }
  };

  const token = localStorage.getItem('token');
  const userName = localStorage.getItem('user_name') || 'Б';

  return (
    <div className="landing-page">
      
      <header className="landing-header">
        <div className="logo-container">
          <img src="/logo.png" alt="Логотип" className="logo-img" />
        </div>
        <nav className="header-nav">
          {token ? (
            <>
              <Link to="/create-room" className="header-btn btn-green">Создать игру</Link>
              <Link to="/room/join" className="header-btn btn-red">Войти в игру</Link>
              <Link to="/profile" className="user-avatar">
                {userName.charAt(0).toUpperCase()}
              </Link>
            </>
          ) : (
            <Link to="/login" className="header-btn btn-red">Войти</Link>
          )}
        </nav>
      </header>

      <section className="hero-section">
        <div className="hero-content">
          <div className="hero-title-wrapper">
            <img src="/images/gift-decor.png" alt="Подарок" className="title-icon gift-icon" />
            <h1 className="hero-title">ТАЙНЫЙ САНТА</h1>
            <img src="/images/Stocking.png" alt="Носок" className="title-icon stocking-icon" />
          </div>
          
          <p className="hero-subtitle">
            Организуем тайный обмен<br/>
            подарками между друзьями<br/>
            в Иубип
          </p>
          
          <Link to="/register" className="hero-btn">Участвовать</Link>
        </div>
        
        <div className="hero-collage">
          <img src="/images/people.jpg" alt="Фото 1" className="collage-img img-1" />
          <img src="/images/sitpeople.jpg" alt="Фото 2" className="collage-img img-2" />
          <img src="/images/ssanta.jpg" alt="Санта" className="collage-img img-3" />
          <img src="/images/happypeople.png" alt="Фото 4" className="collage-img img-4" />
          <img src="/images/gift.jpg" alt="Подарок" className="collage-img img-5" />
        </div>
      </section>

      <section className="about-section" id="about">
        <div className="about-card">
          <h2>ЧТО ТАКОЕ<br/>ТАЙНЫЙ САНТА?</h2>
          <p>
            Игра анонимного обмена подарками.<br/>
            Каждый случайно становится Тайным Сантой для другого. Вы знаете, кому дарите, но не знаете, кто дарит вам. 14.12 дарим подарки в актовом зале.
          </p>
          <button className="about-btn" onClick={() => scrollToSection('faq')}>Получить приглашение</button>
        </div>
        <div className="about-image-container">
          <img src="/images/Frame 17.png" alt="Люди с подарками" className="about-img" />
          <div className="carousel-controls">
            <button className="arrow-btn">‹</button>
            <button className="arrow-btn">›</button>
          </div>
        </div>
      </section>

      <section className="faq-section" id="faq">
        <h2 className="section-title">ЧАСТЫЕ ВОПРОСЫ</h2>
        
        <div className="faq-list">
          <div className="faq-item">
            <div className="faq-question">
              <span>Что делать, если я не знаю, что подарить человеку?</span>
              <span>+</span>
            </div>
            <div className="faq-answer">
              Используйте его Вишлист как источник вдохновения! Если идей нет, всегда безопасно выбрать универсальный подарок: качественный кофе или чай, красивый блокнот, сертификат в книжный, набор для творчества.
            </div>
          </div>
          
          <div className="faq-item">
            <div className="faq-question">
              <span>Можно ли дарить подарки, сделанные своими руками?</span>
              <span>+</span>
            </div>
          </div>

          <div className="faq-item">
            <div className="faq-question">
              <span>Я не получил письмо с результатами жеребьевки. Что делать?</span>
              <span>+</span>
            </div>
          </div>

          <div className="faq-item">
            <div className="faq-question">
              <span>Что делать, если я не знаю, что подарить человеку?</span>
              <span>+</span>
            </div>
          </div>

          <div className="faq-item">
            <div className="faq-question">
              <span>Кому я могу задать вопрос?</span>
              <span>+</span>
            </div>
          </div>
        </div>
        
        <div className="holly-decor">
          <img src="/images/Mistletoe.png" alt="Декор" />
        </div>
      </section>

      <section className="rules-section" id="rules">
        <h2 className="section-title">ПРАВИЛА ИГРЫ</h2>
        
        <div className="rules-grid">
          
          <div className="rule-card green-card">
            <div className="rule-content">
              <h3>Выбор подарка</h3>
              <p>После жеребьевки ты получишь имя получателя. Выбирая варианты, учитывай интересы человека.</p>
            </div>
            <div className="rule-decor decor-branch">
               <img src="/images/branch.png" alt="Ветка" />
            </div>
          </div>
          
          <div className="rule-card image-card">
            <img src="/images/Frame 33.png" alt="Подарки" />
          </div>

          <div className="rule-card green-card">
            <div className="rule-content">
              <h3>Анонимность</h3>
              <p>Запрещено раскрывать, кому вы готовите подарок. Тайна должна сохраняться до момента вручения.</p>
            </div>
            <div className="rule-decor decor-bell">
               <img src="/images/bell.png" alt="Колокольчик" />
            </div>
          </div>

          <div className="rule-card red-card">
            <div className="rule-content">
              <h3>Бюджет</h3>
              <p>Стоимость твоего подарка не должна превышать сумму 1000₽. Это правило обязательно для всех.</p>
            </div>
            <div className="rule-decor decor-candy">
               <img src="/images/candy.png" alt="Конфета" />
            </div>
          </div>
          
          <div className="rule-card image-card">
            <img src="/images/Frame 33 (1).png" alt="Подарки" />
          </div>

          <div className="rule-card red-card">
            <div className="rule-content">
              <h3>Рекомендации по подаркам</h3>
              <p>Книги, канцелярские товары, сладости, предметы для дома, хобби-товары.</p>
            </div>           
          </div>

        </div>
      </section>

      <footer className="landing-footer" id="footer">
        <div className="footer-content">
          <div className="footer-logo">ТАЙНЫЙ САНТА</div>
          
          <div className="footer-links">
            <button onClick={() => scrollToSection('about')} className="footer-link">Что это</button>
            <button onClick={() => scrollToSection('rules')} className="footer-link">Правила</button>
            <button onClick={() => scrollToSection('faq')} className="footer-link">Вопросы</button>
          </div>
          
          <div className="footer-copyright">
            © Все права защищены
          </div>
        </div>
      </footer>

    </div>
  );
}

export default LandingPage;