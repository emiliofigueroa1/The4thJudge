import Apex from '../../components/Apex';
import Unlock from './Unlock';
import { hasLabAccess } from '../access';
import './apex.css';
export const dynamic = 'force-dynamic';
export const metadata = {
  title: 'The Apex · The Fourth Judge',
  robots: { index: false, follow: false },
};
export default async function Page() {
  return (await hasLabAccess()) ? <Apex /> : <Unlock />;
}
