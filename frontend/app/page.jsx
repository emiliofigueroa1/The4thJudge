import Arcade from '../components/Arcade';
import SiteInfo from '../components/SiteInfo';
export default function Home() {
  return (
    <SiteInfo online={Boolean(process.env.JUDGE_PUBLIC_ORIGIN)}>
      <Arcade />
    </SiteInfo>
  );
}
