import { LazyMotion, MotionConfig, domMax } from 'framer-motion'
import { Navbar } from './components/Navbar'
import { Hero } from './components/Hero'
import { Gallery } from './components/Gallery'
import { ArtistIntroduction } from './components/ArtistIntroduction'
import { Organic } from './components/Organic'
import { Packages } from './components/Packages'
import { ServiceAreas } from './components/ServiceAreas'
import { Faq } from './components/Faq'
import { Booking } from './components/Booking'
import { Footer } from './components/Footer'
import { FloatingWhatsApp } from './components/FloatingWhatsApp'
import { Cursor } from './components/Cursor'
import { LightboxProvider } from './components/Lightbox'

export default function App() {
  return (
    <LazyMotion features={domMax} strict>
      <MotionConfig reducedMotion="user">
        <LightboxProvider>
          <a className="skip-link" href="#main">Skip to content</a>
          <Navbar />
          <main id="main">
            <Hero />
            <Gallery />
            <ArtistIntroduction />
            <Organic />
            <Packages />
            <ServiceAreas />
            <Faq />
            <Booking />
          </main>
          <Footer />
          <FloatingWhatsApp />
          <Cursor />
        </LightboxProvider>
      </MotionConfig>
    </LazyMotion>
  )
}
