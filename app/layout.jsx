export const metadata = {
  metadataBase: new URL('https://www.eaglebytes.in'),
  title: 'EagleBytes',
  description: 'Web design, software, AI agents, automation and digital marketing for businesses.',
  icons: { icon: '/favicon.svg' }
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
