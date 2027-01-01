import { useEffect, useState, type FormEvent } from 'react'
import { AnimatePresence, m } from 'framer-motion'
import { Phone, Globe, MapPin, ArrowUpRight } from 'lucide-react'
import { BUSINESS, SOCIAL, MAPS_URL, WHATSAPP_NUMBER, whatsappLink } from '../config/site'
import { SERVICE_TYPES } from '../data/packages'
import { Reveal, RevealText, ease } from './Reveal'
import { WhatsAppIcon, InstagramIcon, FacebookIcon } from './BrandIcons'

interface Values {
  firstName: string
  lastName: string
  contact: string
  date: string
  service: string
  location: string
}
const EMPTY: Values = { firstName: '', lastName: '', contact: '', date: '', service: '', location: '' }
type Errors = Partial<Record<keyof Values, string>>

const today = () => {
  const d = new Date()
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 10)
}
const isEmail = (s: string) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s)
const isPhone = (s: string) => /^(\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}$/.test(s.replace(/\s+/g, ' ').trim())

function validate(v: Values): Errors {
  const e: Errors = {}
  if (v.firstName.trim().length < 2) e.firstName = 'Please enter your first name.'
  if (!v.contact.trim()) e.contact = 'Please add a phone number or email.'
  else if (!isEmail(v.contact.trim()) && !isPhone(v.contact)) e.contact = 'Enter a 10-digit mobile number or a valid email.'
  if (!v.date) e.date = 'Please choose your event date.'
  else if (v.date < today()) e.date = 'The event date can’t be in the past.'
  if (!v.service) e.service = 'Please choose a service.'
  if (v.location.trim().length < 2) e.location = 'Please tell us where the event is.'
  return e
}

function formatDate(iso: string) {
  const [y, mo, d] = iso.split('-').map(Number)
  return new Date(y, mo - 1, d).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })
}

function buildMessage(v: Values) {
  return [
    `Hello Trisha! I visited ${BUSINESS.fullName} and would like to book an appointment.`,
    '',
    `*Name:* ${[v.firstName.trim(), v.lastName.trim()].filter(Boolean).join(' ')}`,
    `*Contact:* ${v.contact.trim()}`,
    `*Event date:* ${formatDate(v.date)}`,
    `*Service:* ${v.service}`,
    `*Location:* ${v.location.trim()}`,
    '',
    'Please share your availability and pricing. Thank you!',
  ].join('\n')
}

/** Book an Appointment (left) + Get in Touch (right). Submitting opens WhatsApp. */
export function Booking() {
  const [v, setV] = useState<Values>(EMPTY)
  const [errors, setErrors] = useState<Errors>({})
  const [sent, setSent] = useState(false)

  // A package's "Book Now" pre-selects it here.
  useEffect(() => {
    const on = (e: Event) => {
      const name = (e as CustomEvent<string>).detail
      setSent(false)
      setV((p) => ({ ...p, service: name }))
      setErrors((p) => ({ ...p, service: undefined }))
    }
    window.addEventListener('choose-service', on)
    return () => window.removeEventListener('choose-service', on)
  }, [])

  const set = (k: keyof Values) => (e: { target: { value: string } }) => {
    setV((p) => ({ ...p, [k]: e.target.value }))
    if (errors[k]) setErrors((p) => ({ ...p, [k]: undefined }))
  }

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const errs = validate(v)
    setErrors(errs)
    const first = Object.keys(errs)[0]
    if (first) {
      document.getElementById(`f-${first}`)?.focus()
      return
    }
    window.open(whatsappLink(buildMessage(v)), '_blank', 'noopener,noreferrer')
    setSent(true)
  }

  const field = (k: keyof Values) => ({
    id: `f-${k}`,
    name: k,
    value: v[k],
    onChange: set(k),
    'aria-invalid': errors[k] ? true : undefined,
    'aria-describedby': errors[k] ? `e-${k}` : undefined,
  })
  const err = (k: keyof Values) =>
    errors[k] ? (
      <span className="field__error" id={`e-${k}`} role="alert">
        {errors[k]}
      </span>
    ) : null

  return (
    <section id="booking" className="section booking" aria-labelledby="booking-title">
      <div className="container">
        <header className="section-head section-head--center">
          <Reveal>
            <p className="eyebrow">Book an Appointment</p>
          </Reveal>
          <h2 id="booking-title" className="section-title">
            <RevealText text="Your Special Day" /> <RevealText text="Deserves Beautiful Art." className="italic" delay={0.1} />
          </h2>
          <Reveal delay={0.1}>
            <p className="section-intro">
              Planning your wedding, engagement, or special celebration? Get in touch with Trisha to discuss your custom
              mehendi requirements.
            </p>
          </Reveal>
        </header>

        <div className="booking__grid">
          <Reveal className="booking__card">
            <AnimatePresence mode="wait">
              {sent ? (
                <m.div key="sent" className="booking__sent" role="status" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.5, ease }}>
                  <h3>Your message is ready in WhatsApp</h3>
                  <p>
                    Press <strong>send</strong> in WhatsApp to deliver it. Trisha will reply with her availability and
                    pricing — your date is confirmed once you agree the details together.
                  </p>
                  <div className="booking__sent-actions">
                    <a className="btn btn--light" href={whatsappLink(buildMessage(v))} target="_blank" rel="noopener noreferrer">
                      <WhatsAppIcon size={18} /> <span>Open WhatsApp again</span>
                    </a>
                    <button type="button" className="btn btn--ghost-light" onClick={() => setSent(false)}>
                      <span>Edit details</span>
                    </button>
                  </div>
                </m.div>
              ) : (
                <m.form key="form" onSubmit={onSubmit} noValidate initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                  <h3 className="booking__card-title">Book an Appointment</h3>
                  <div className="form-grid">
                    <label className="field">
                      <span className="field__label">First Name *</span>
                      <input {...field('firstName')} type="text" autoComplete="given-name" required placeholder="First name" />
                      {err('firstName')}
                    </label>
                    <label className="field">
                      <span className="field__label">Last Name</span>
                      <input {...field('lastName')} type="text" autoComplete="family-name" placeholder="Last name" />
                    </label>
                    <label className="field field--full">
                      <span className="field__label">Phone or Email *</span>
                      <input {...field('contact')} type="text" inputMode="email" autoComplete="tel" required placeholder="98xxxxxxxx or you@email.com" />
                      {err('contact')}
                    </label>
                    <label className="field">
                      <span className="field__label">Event Date *</span>
                      <input {...field('date')} type="date" min={today()} required />
                      {err('date')}
                    </label>
                    <label className="field">
                      <span className="field__label">Service Type *</span>
                      <select {...field('service')} required>
                        <option value="" disabled>Select a service</option>
                        {SERVICE_TYPES.map((t) => <option key={t}>{t}</option>)}
                      </select>
                      {err('service')}
                    </label>
                    <label className="field field--full">
                      <span className="field__label">Event Location *</span>
                      <input {...field('location')} type="text" autoComplete="address-level2" required placeholder="e.g. Maslandapur, Barasat, Kalyani" />
                      {err('location')}
                    </label>
                  </div>
                  <button type="submit" className="btn btn--light btn--block">
                    <WhatsAppIcon size={18} />
                    <span>Send Booking Request</span>
                  </button>
                  <p className="form-note">Opens WhatsApp with your details — nothing is booked automatically.</p>
                </m.form>
              )}
            </AnimatePresence>
          </Reveal>

          <Reveal className="contact-card" delay={0.1}>
            <div id="contact" className="contact-card__anchor" />
            <h3 className="contact-card__title">Get in Touch</h3>
            <p className="contact-card__text">
              Questions about designs, dates or travel? Trisha replies personally on WhatsApp.
            </p>
            <ul className="contact-card__list">
              <li>
                <Phone size={18} strokeWidth={1.4} aria-hidden="true" />
                <a href={`tel:+${WHATSAPP_NUMBER}`}>{BUSINESS.phoneDisplay}</a>
              </li>
              <li>
                <Globe size={18} strokeWidth={1.4} aria-hidden="true" />
                <a href="https://mehendibytrisha.in/">{BUSINESS.domain}</a>
              </li>
              <li>
                <MapPin size={18} strokeWidth={1.4} aria-hidden="true" />
                <a href={MAPS_URL} target="_blank" rel="noopener noreferrer">
                  {BUSINESS.locality}, {BUSINESS.region}
                </a>
              </li>
            </ul>
            <a className="btn btn--wa btn--block" href={whatsappLink()} target="_blank" rel="noopener noreferrer">
              <WhatsAppIcon size={18} />
              <span>Chat on WhatsApp</span>
            </a>
            <div className="contact-card__social">
              {SOCIAL.instagram && (
                <a href={SOCIAL.instagram} target="_blank" rel="noopener noreferrer" aria-label="Instagram">
                  <InstagramIcon size={18} /> <span>@{SOCIAL.instagramHandle}</span> <ArrowUpRight size={14} strokeWidth={1.6} />
                </a>
              )}
              {SOCIAL.facebook && (
                <a href={SOCIAL.facebook} target="_blank" rel="noopener noreferrer" aria-label="Facebook">
                  <FacebookIcon size={18} /> <span>Facebook</span> <ArrowUpRight size={14} strokeWidth={1.6} />
                </a>
              )}
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  )
}
