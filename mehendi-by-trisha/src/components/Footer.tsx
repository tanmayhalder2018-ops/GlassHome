import { NAV_LINKS, SOCIAL, BUSINESS, whatsappLink } from '../config/site'
import { Wordmark } from './Navbar'
import { WhatsAppIcon, InstagramIcon, FacebookIcon } from './BrandIcons'

const year = new Date().getFullYear()

export function Footer() {
  return (
    <footer className="footer">
      <div className="container footer__inner">
        <div className="footer__brand">
          <Wordmark light />
          <p className="footer__tagline">{BUSINESS.tagline}</p>
          <p className="footer__areas">
            Bridal &amp; custom mehendi in {BUSINESS.locality} — home &amp; venue visits across North 24 Parganas, Nadia and
            Kolkata.
          </p>
        </div>
        <nav className="footer__nav" aria-label="Footer">
          {NAV_LINKS.map((l) => (
            <a key={l.id} href={`#${l.id}`}>{l.label}</a>
          ))}
          <a href="#about">About Trisha</a>
          <a href="#areas">Service Areas</a>
          <a href="#faq">FAQ</a>
        </nav>
        <div className="footer__social">
          <a href={whatsappLink()} target="_blank" rel="noopener noreferrer" aria-label="WhatsApp">
            <WhatsAppIcon size={18} />
          </a>
          {SOCIAL.instagram && (
            <a href={SOCIAL.instagram} target="_blank" rel="noopener noreferrer" aria-label="Instagram">
              <InstagramIcon size={18} />
            </a>
          )}
          {SOCIAL.facebook && (
            <a href={SOCIAL.facebook} target="_blank" rel="noopener noreferrer" aria-label="Facebook">
              <FacebookIcon size={18} />
            </a>
          )}
        </div>
      </div>
      <div className="container footer__bottom">
        <p>© {year} {BUSINESS.fullName}. All designs and photographs © {BUSINESS.artist}.</p>
        <a href="#home">Back to top ↑</a>
      </div>
    </footer>
  )
}
