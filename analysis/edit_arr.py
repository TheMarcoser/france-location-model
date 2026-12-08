import json
D=json.load(open('/home/claude/site/data.json'))
import pandas as pd
r=pd.read_json('/home/claude/work/rank_arr.json',dtype={'c':str})
D['rank']=json.loads(r.to_json(orient='records',force_ascii=False))
D['model2']['r2_99']=0.828
C=D['cities']
def sub(city,field,a,b):
    assert a in C[city][field],(city,field,a); C[city][field]=C[city][field].replace(a,b)
sub('Clamart','why',' Only 1 salon in 38 closed last year, the lowest closure rate in the top 10, and population grew 3.3% a year in 2019–22, the fastest here.',' Population grew 3.3% a year in 2019–22, the fastest here.')
sub('Clamart','w',"The number of salon shops hasn't grown in five years (29 in 2021, 29 now), and only","Salon shops have barely grown in five years (29 in 2021, 33 now), 6.9% closed in the last 12 months, and only")
sub('Cergy','why','Shop salons went from 27 to 38 in five years','Shop salons went from 27 to 44 in five years')
sub('Toulouse','why','and shop salons rose from 323 to 409 in five years (+27%).','and shop salons rose from 323 to 452 in five years (+40%).')
sub('Toulouse','w',"9.6% of salons closed in the last year and 63 men's salons already exist","7.6% of shop salons closed in the last 12 months, the highest in the top 10, and 63 men's salons already exist")
sub('Rennes','why','and shop salons grew from 148 to 164.','and shop salons grew from 148 to 178.')
sub('Villejuif','w',"9.4% of salons closed last year and the number of shop salons hasn't grown in five years (23 then and now).","Shop salons haven't grown in five years (23 in 2021, 24 now), and only 2 of the 4 opened in 2019–21 are still open.")
sub('Noisy-le-Grand','why','Only 4.7% closed last year. Shop salons grew from 29 to 41 in five years','4.9% of shop salons closed in the last 12 months. Shop salons grew from 29 to 53 in five years')
sub('Antony','w','no growth in shop salons in five years (25 then and now)','almost no growth in shop salons in five years')
sub('Villeurbanne','w',"9.9% of salons closed last year, the highest in the top 10: easy to open, hard to last.","Two sources disagree on churn: the business register shows only 3.4% of shop salons closed in the last 12 months, while Étude Locale counted 9.9% of all salons closing to November 2026. Treat its survival score with some caution.")
sub('Pessac','why','solid income (€28,840) and only 5.9% closed last year. Shop salons grew from 34 to 40.','solid income (€28,840) and 5.0% of shop salons closed in the last 12 months. Shop salons grew from 34 to 46.')
sub('Pessac','v','in the top 12 in every version of the ranking.','in the top 12 in every version of the ranking.')
C['Paris 15e']=dict(v="The best-placed arrondissement: well-off, busy, and its salons tend to last.",
 why="Paris's most populous arrondissement (about 230,000 residents), with a median income of €37,160. It has about as many hairdressers as expected (792 residents per salon), so it ranks on quality, not on an empty market: 69% of the 26 shop salons opened in 2019–21 are still open, only 4.6% closed in the last 12 months, and shop salons grew from 163 to 213 in five years.",
 ch=[["Apur counted 4,576 shops and nearly 900 restaurants in 2023, including the 45,000 m² Beaugrenelle centre; only 9.3% of shop premises were empty, against 10.9% across Paris.","https://cdn.paris.fr/paris/2025/08/08/le-commerce-dans-le-quartier-cq-dupleix-la-motte-picquet-qaam.pdf"],
     ["The city is running urban renewal in Bartholomé-Brancion, which includes reviving the local economy.","https://www.paris.fr/pages/projet-15e-bartholome-brancion-23357"],
     ["Bargue-Procession is another neighbourhood in transition (city update October 2026).","https://www.paris.fr/pages/bargue-procession-poursuit-sa-transition-15e-35746"],
     ["The southern parts around Parc André-Citroën and Suzanne-Lenglen are more residential, with fewer shops.","https://cdn.paris.fr/paris/2025/03/19/activite-economique-dans-le-quartier-cq-citroen-14-03-U1ce.pdf"]],
 w="The population is flat (0.0% a year in 2019–22), rents are Paris rents, and there are already 19 men's salons. Choose the street, not just the arrondissement.",
 fit="A premium barbershop on one of its main shopping streets, aimed at working adults.")
json.dump(D,open('/home/claude/site/data.json','w'),ensure_ascii=False,separators=(',',':'))

p='/home/claude/site/index.html'; t=open(p).read()
def rep(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:80]); t=t.replace(a,b)
rep("<h2>The 10 best of France's 99 largest cities to open a barbershop</h2>","<h2>The 10 best places to open a barbershop in France's largest cities</h2>")
rep('<p style="max-width:860px">We scored the 99 largest cities on room left','<p style="max-width:860px">We compared 141 places: France\'s 96 largest cities outside Paris, Lyon and Marseille, plus the 45 arrondissements of those three, since a Paris arrondissement is a market of its own. We scored each on room left')
rep("How accurate is the model on these 99 cities?","How accurate is the model on these 141 places?")
rep("Across the 99 cities, the gap alone doesn't predict","Across these places, the gap alone doesn't predict")
rep('99 largest cities"></svg></div> <p class="small mute">Each dot','141 places"></svg></div> <p class="small mute">Each dot') if '99 largest cities"></svg></div> <p class="small mute">Each dot' in t else None
t=t.replace('aria-label="Predicted against actual salons per 10,000 residents, 99 largest cities"','aria-label="Predicted against actual salons per 10,000 residents, 141 places"')
rep("Each dot is a city:","Each dot is a city or an arrondissement:")
# accuracy numbers
rep('<div class="bigN" style="font-size:44px">81%</div>','<div class="bigN" style="font-size:44px">83%</div>')
rep('<div class="bigN" style="font-size:44px">±9%</div>','<div class="bigN" style="font-size:44px">±10%</div>')
rep('<div class="bigN" style="font-size:44px">84%</div><div class="small mute">of cities within ±20%</div>','<div class="bigN" style="font-size:44px">75%</div><div class="small mute">of places within ±20%</div>')
rep("<li>Half the cities are within ±10% of the prediction, 84% within ±20% and 91% within ±30%.</li>","<li>Half the places are within ±10% of the prediction, 75% within ±20% and 87% within ±30%. Arrondissements are a little harder to predict than whole cities (typical miss ±13%), because people cross arrondissement borders for a haircut.</li>")
rep("would miss by 23% for the typical city.","would miss by 25% for the typical place.")
rep("Aulnay-sous-Bois, Montreuil and Cherbourg have 27–31% fewer salons than predicted; Drancy and Cannes have about 45% more.","Paris 4e, Marseille 16e, Aulnay-sous-Bois and Marseille 14e have 30–35% fewer salons than predicted; Lyon 6e, Drancy, Paris 1er and Lyon 2e have 45–50% more. Central arrondissements like Paris 1er and Lyon 2e draw clients who live elsewhere.")
rep("for(const n of ['Clamart','Rennes','Drancy','Cannes','Paris'])","for(const n of ['Toulouse','Paris 15e','Paris 4e','Paris 1er','Lyon 6e','Drancy'])")
# ranking section
rep("<p>We scored France's 99 largest cities on six things an investor would look at, using two independent sources for openings and closures: the business register over five years, and Étude Locale over the last 12 months.","<p>We scored 141 places, France's 96 largest cities plus the 45 arrondissements of Paris, Lyon and Marseille, on six things an investor would look at. Openings and closures come from the business register, over five years and over the last 12 months, the same source for every place. Étude Locale has no arrondissement data, so it is no longer used in the score.")
rep("across the 99 cities, it does not predict more openings or fewer closures","across these places, it does not predict more openings or fewer closures")
rep("Closed, 12 months: share of salons closed to Nov 2026 (Étude Locale).","Closed, 12 months: share of shop salons closed between May 2025 and May 2026 (business register). Students: university enrolment per resident, not available by arrondissement (median used).")
rep("Six towns stay in the top 12 in every version of the data and method we ran (1-year flows only, 5-year only, both, and both with each version of the full model):","These places are in the top 12 both in the earlier city-only ranking and in this one with arrondissements:")
# model section mentions
rep("<b>81%</b> on the 99 big cities it never saw","<b>83%</b> on the largest cities and the Paris, Lyon and Marseille arrondissements, unseen")
rep("On the 99 largest cities the new model predicts <b id=\"m99\"></b> of the differences out of sample.","On the 141 places of the ranking (96 largest cities plus 45 arrondissements) the new model predicts <b id=\"m99\"></b> of the differences out of sample.")
# rank row label 2021->2026 uses shops25 -> shops
rep("row('Shop salons 2021 → 2026',x.shops21+' → '+x.shops25)","row('Shop salons May 2021 → May 2026',x.shops21+' → '+x.shops)")
open(p,'w').write(t); print('ok')
