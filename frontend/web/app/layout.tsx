import './globals.css'

export const metadata = {
  title: 'Alfred',
  applicationName: 'Alfred',
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, statusBarStyle: 'black-translucent', title: 'Alfred' },
  icons: {
    icon: ['/icon-192.png', '/icon-512.png'],
    apple: '/icon-192.png',
  },
}
export const viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#141A24',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}