import unittest
import elo
from ranking_monitor import Calibration, sample_line, model_line, java_scores, compile_scorer

class Ratings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fields=compile_scorer()

    def test_linear(self):
        fields=self.fields
        scale=[dict(points=4 if i<16 else 3,low=0,high=200,preferred='Higher') for i in range(28)]
        lines=[model_line('test',scale)]
        for number in (0,100,200,400,None,100):
            lines.append(sample_line('test',[number]*len(fields),True))
        scale[0]['preferred']='Lower'
        lines.extend([model_line('inverse',scale),sample_line('inverse',[0]*28,True)])
        values=list(java_scores(lines))
        self.assertEqual([s for s,_ in values],[0,50,100,100,0,50,4])
        self.assertEqual(values[1],values[5])

    def test_distinct_thresholds(self):
        calibration=Calibration(['significantStrikesLanded','significantStrikesLandedOnGround'])
        for _ in range(100):
            rows=[[80,20],[40,0]]
            calibration.observe(rows,rows,[900,900],1,True)
        self.assertEqual([x['high'] for x in calibration.scales()],[200,20])

    def test_carry_and_no_future_changes(self):
        def bout(day,result,margin):
            return dict(id=day,date=day,ids=('a','b'),names=('A','B'),outcome=result,
                results={1:('W','L'),0:('L','W'),None:('NC','NC'),.5:('D','D')}[result],margin=margin)
        series=[bout('1',1,25),bout('2',None,0),bout('3',.5,0)]
        board,rows=elo.replay(series)
        self.assertEqual(rows[0][7:9],(20,16))
        self.assertEqual(rows[2][5:9],(1520,1516,0,0))
        self.assertLess(rows[4][7],0)
        self.assertEqual(sum(r[2] for r in board),3000)
        self.assertEqual(elo.replay(series+[bout('4',0,-10)])[1][:6],rows)

    def test_draw_and_swap(self):
        self.assertAlmostEqual(elo.update(1500,1675,1,12),-elo.update(1675,1500,0,-12))
        self.assertAlmostEqual(elo.update(1500,1500,.5,14),0)
        self.assertGreater(elo.update(1500,1690,1),elo.update(1500,1400,1))

if __name__=='__main__':
    unittest.main()
