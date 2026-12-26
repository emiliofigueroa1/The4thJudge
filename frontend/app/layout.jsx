import './style.css';
import './dive.css';
export const metadata = {
  title: 'The Fourth Judge · Replay Arcade',
  description: 'Revisit historical UFC results and compare judging scorecards.',
};
export default function Layout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
