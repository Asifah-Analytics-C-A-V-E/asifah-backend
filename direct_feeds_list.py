"""
direct_feeds_list.py -- Asifah Analytics, Middle East backend
v1.0.0 -- 27 December 2026

The free public feeds that direct_feeds.py reads when Google News refuses a search.

Each feed was opened on Dec 27 2026 and checked: it is the outlet's own address, it
had stories of the last few days, and the stories had links and dates. Left out:
sites that refuse automated reading, and sites that refuse this server (HTTP 403).

FEEDS
  name    the outlet's own name, as it is counted
  aka     other names for the same outlet, so that it never counts twice
  region  True: the outlet covers many countries, so its headline must name this one
  lang    the feed's language

COUNTRIES
  feeds   read in this order
  words   a story counts only when one of these is in it. Whole words; a * ends an open word.
  local   more words, for the country's own outlets only: names that mean something else abroad
  without phrases to look past, such as "South Sudan" for Sudan
"""

BACKEND = 'me'

FEEDS = {
    'shafaq': {'name': 'Shafaq News', 'url': 'https://shafaq.com/rss/en', 'lang': 'en',
        'aka': ('shafaq.com', 'Shafaaq News', 'شفق نيوز')},
    'iraqinews': {'name': 'Iraqi News', 'url': 'https://www.iraqinews.com/feed/', 'lang': 'en',
        'aka': ('iraqinews.com',)},
    'newarab': {'name': 'The New Arab', 'url': 'https://www.newarab.com/rss', 'lang': 'en', 'region': True,
        'aka': ('newarab.com',)},
    'mee': {'name': 'Middle East Eye', 'url': 'https://www.middleeasteye.net/rss', 'lang': 'en', 'region': True,
        'aka': ('middleeasteye.net',)},
    'aje': {'name': 'Al Jazeera', 'url': 'https://www.aljazeera.com/xml/rss/all.xml', 'lang': 'en', 'region': True,
        'aka': ('aljazeera.com', 'Al Jazeera English')},
    'timeskw': {'name': 'Times Kuwait', 'url': 'https://timeskuwait.com/feed/', 'lang': 'en',
        'aka': ('timeskuwait.com', 'TimesKuwait', 'The Times Kuwait')},
    'arabtimes': {'name': 'Arab Times', 'url': 'https://www.arabtimesonline.com/rssfeed/47/', 'lang': 'en', 'region': True,
        'aka': ('arabtimesonline.com', 'Arab Times Kuwait', 'Arab Times Online', 'Arab Times Kuwait News')},
    'newsyemen': {'name': 'NewsYemen', 'url': 'https://www.newsyemen.net/feed/rss.xml', 'lang': 'ar',
        'aka': ('newsyemen.net', 'نيوزيمن', 'نيوز يمن')},
    'enab': {'name': 'Enab Baladi', 'url': 'https://english.enabbaladi.net/feed/', 'lang': 'en',
        'aka': ('enabbaladi.net', 'english.enabbaladi.net')},
    'jpost': {'name': 'The Jerusalem Post', 'url': 'https://www.jpost.com/rss/rssfeedsfrontpage.aspx', 'lang': 'en', 'region': True,
        'aka': ('jpost.com', 'Jerusalem Post', 'JPost')},
    'hayom': {'name': 'Israel Hayom', 'url': 'https://www.israelhayom.com/feed/', 'lang': 'en',
        'aka': ('israelhayom.com',)},
    'iranintl': {'name': 'Iran International', 'url': 'https://www.iranintl.com/en/feed', 'lang': 'en',
        'aka': ('iranintl.com', 'ایران اینترنشنال')},
    'egind': {'name': 'Egypt Independent', 'url': 'https://www.egyptindependent.com/feed/', 'lang': 'en',
        'aka': ('egyptindependent.com',)},
    'dne': {'name': 'Daily News Egypt', 'url': 'https://www.dailynewsegypt.com/feed/', 'lang': 'en',
        'aka': ('dailynewsegypt.com', 'Dailynewsegypt')},
    'mada': {'name': 'Mada Masr', 'url': 'https://www.madamasr.com/en/feed/', 'lang': 'en',
        'aka': ('madamasr.com',)},
    'naharnet': {'name': 'Naharnet', 'url': 'https://www.naharnet.com/tags/lebanon/en/feed.atom', 'lang': 'en',
        'aka': ('naharnet.com',)},
    'almonitor': {'name': 'Al-Monitor', 'url': 'https://www.al-monitor.com/rss', 'lang': 'en', 'region': True,
        'aka': ('al-monitor.com',)},
}

COUNTRIES = {
    'iraq': {
        'feeds': ['shafaq', 'iraqinews', 'newarab', 'mee', 'aje'],
        'words': ['iraq*', 'baghdad', 'erbil', 'basra', 'mosul', 'kirkuk', 'sulaymaniyah', 'anbar', 'najaf', 'karbala', 'diyala',
                  'sinjar', 'kurdistan', 'peshmerga', 'hashd', 'pmf', 'kataib', 'kataeb', 'al-zaidi']},
    'kuwait': {
        'feeds': ['timeskw', 'arabtimes', 'newarab', 'mee', 'aje'],
        'words': ['kuwait*', 'bubiyan', 'mina al-ahmadi']},
    'yemen': {
        'feeds': ['newsyemen', 'newarab', 'mee', 'aje'],
        'words': ['yemen*', 'houthi*', 'sanaa', "sana'a", 'aden', 'hodeidah', 'hudaydah', 'marib', 'taiz', 'saada', 'hadramaut',
                  'hadhramaut', 'ras isa', 'اليمن', 'يمني', 'الحوثي', 'حوثي', 'صنعاء', 'عدن', 'الحديدة', 'مأرب',
                  'تعز', 'صعدة', 'حضرموت'],
        'local': ['stc']},
    'syria': {
        'feeds': ['enab', 'newarab', 'mee', 'aje'],
        'words': ['syria*', 'damascus', 'aleppo', 'homs', 'hama', 'idlib', 'latakia', 'tartus', 'daraa', 'quneitra', 'suwayda',
                  'sweida', 'deir ez-zor', 'raqqa', 'hasakah', 'qamishli', 'manbij', 'sharaa', 'al-sharaa', 'sdf',
                  'golan']},
    'israel': {
        'feeds': ['jpost', 'hayom', 'newarab', 'aje'],
        'words': ['israel*', 'idf', 'knesset', 'netanyahu', 'eisenkot', 'tel aviv', 'jerusalem', 'west bank', 'gaza', 'shin bet',
                  'mossad', 'hamas']},
    'iran': {
        'feeds': ['iranintl', 'newarab', 'aje'],
        'words': ['iran*', 'tehran', 'khamenei', 'irgc', 'pezeshkian', 'araghchi', 'hormuz', 'isfahan', 'natanz', 'fordow',
                  'quds force']},
    'egypt': {
        'feeds': ['egind', 'dne', 'mada', 'newarab'],
        'words': ['egypt*', 'cairo', 'sisi', 'sinai', 'suez', 'alexandria', 'renaissance dam', 'abdelatty']},
    'libya': {
        'feeds': ['newarab', 'mee', 'aje'],
        'words': ['libya*', 'benghazi', 'haftar', 'dbeibah', 'misrata', 'sirte', 'sebha', 'kufra', 'lna']},
    'lebanon': {
        'feeds': ['naharnet', 'newarab', 'mee', 'almonitor', 'aje'],
        'words': ['leban*', 'beirut', 'hezbollah', 'hizballah', 'hizbullah', 'hizbollah', 'unifil', 'litani', 'aoun', 'berri',
                  'dahiyeh', 'dahieh', 'sidon', 'nabatieh', 'bekaa', 'baalbek', 'qassem', 'naqoura', 'blue line'],
        'local': ['salam', 'tyre']},
}
