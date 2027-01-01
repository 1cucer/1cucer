"""Writes README.md: every picture is a film, with a still for those who prefer less motion."""
import sys
HOUSE='https://github.com/houseofcucer' # where the button of the opening leads; one day the website of the house
D='./assets/motion/'; LI='https://www.linkedin.com/'; CO=LI+'company/cucer-'; GH='https://github.com/thecucer/'
def pic(n,alt,url=None,w='100%'):
    M='(prefers-reduced-motion: reduce)'; W='(min-width: 768px)'; K='(prefers-color-scheme: dark)'; s=''
    for still in(1,0):
        for wide in(1,0):
            for dark in(1,0):
                q=' and '.join(([M] if still else [])+([W] if wide else [])+([K] if dark else [])); f=f'{D}{n}-{"wide" if wide else "narrow"}-{"dark" if dark else "light"}'
                s+=f'<source{f""" media="{q}\"""" if q else ""} srcset="{f}.{"webp" if still else "avif"}"{"" if still else " type=\"image/avif\""}>'
    p=f'<picture>{s}<img alt="{alt}" src="{D}{n}-wide-dark.webp" width="{w}" align="top"></picture>'
    return f'<a href="{url}">{p}</a>' if url else p
o=''.join(pic(f'time{i+1}',f'Cucer {n}, {y}',CO+n.lower(),'25%') for i,(n,y) in enumerate([('Holdings',2221),('Intelligence',2416),('Luxury',2610),('Media',2805)]))
o+=pic('hero','The house of Cucer. Some build for the year. We build for generations. Senior AI engineer. Quantitative trader. Enter the house.',HOUSE)
o+=pic('holdings','Cucer Holdings. Holdings that outlive us. Private capital, proprietary trading, long-term ownership.',CO+'holdings')
o+=pic('intelligence','Cucer Intelligence. Intelligence that outlives us. Android and iOS apps, websites, Kotlin Multiplatform, AI assistants, automation and integrations. See the app.',GH+'cucer-intelligence')
o+=pic('cucer-bank','Cucer Bank, made by Intelligence. One account, 2,000 futures. See which ones a payment brings down. A demo. See the code.',GH+'cucer-bank')
o+=pic('red-blocks','Red Blocks, made by Intelligence. A falling blocks game in one colour. Android, iOS, desktop and web. See the code.',HOUSE+'/red-blocks')
o+=pic('luxury','Cucer Luxury. Luxury that outlives us. Rare and pre-owned luxury pieces. Jewelry with character.',CO+'luxury')
o+=pic('media','Cucer Media. Seconds that outlive us. Brand films, founder stories, newsletters and books.',CO+'media')
o+=pic('rules','Built with AI, finished by hand. Rarity over quantity. Risk first. Return second. Every piece, yours to keep.',LI+'in/cucer')
o+=pic('door','The door. For founders, brands and collectors who think in decades, not quarters. Message me.',LI+'in/cucer')
open(sys.argv[1],'w').write(f'<p align="center">{o}</p>\n\n<p align="center"><img alt="Profile views" src="https://komarev.com/ghpvc/?username=thecucer&base=110&color=E71419&style=flat-square&label=visitors+to+the+house"></p>\n')
