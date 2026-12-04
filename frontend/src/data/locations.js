export const LOCATION_COUNTRIES = [
  {
    id: 'sa',
    nameEn: 'Saudi Arabia',
    nameAr: 'المملكة العربية السعودية',
    cities: [
      { id: 'sa-riyadh', value: 'Riyadh', nameAr: 'الرياض', aliases: ['الرياض'] },
      { id: 'sa-jeddah', value: 'Jeddah', nameAr: 'جدة', aliases: ['جدة'] },
      { id: 'sa-dammam', value: 'Dammam', nameAr: 'الدمام', aliases: ['الدمام'] },
      { id: 'sa-mecca', value: 'Mecca', nameAr: 'مكة المكرمة', aliases: ['Makkah', 'مكة', 'مكة المكرمة'] },
      { id: 'sa-madinah', value: 'Madinah', nameAr: 'المدينة المنورة', aliases: ['Medina', 'المدينة المنورة'] },
      { id: 'sa-khobar', value: 'Khobar', nameAr: 'الخبر', aliases: ['Al Khobar', 'الخبر'] },
    ],
  },
  {
    id: 'ae',
    nameEn: 'United Arab Emirates',
    nameAr: 'الإمارات العربية المتحدة',
    cities: [
      { id: 'ae-abu-dhabi', value: 'Abu Dhabi', nameAr: 'أبوظبي', aliases: ['أبو ظبي'] },
      { id: 'ae-dubai', value: 'Dubai', nameAr: 'دبي' },
      { id: 'ae-sharjah', value: 'Sharjah', nameAr: 'الشارقة' },
      { id: 'ae-ajman', value: 'Ajman', nameAr: 'عجمان' },
    ],
  },
  {
    id: 'ye',
    nameEn: 'Yemen',
    nameAr: 'اليمن',
    cities: [
      { id: 'ye-sanaa', value: "Sana'a", nameAr: 'صنعاء', aliases: ['Sanaa', 'Sana’a', 'صنعا'] },
      { id: 'ye-aden', value: 'Aden', nameAr: 'عدن' },
      { id: 'ye-taiz', value: 'Taiz', nameAr: 'تعز' },
      { id: 'ye-ibb', value: 'Ibb', nameAr: 'إب' },
      { id: 'ye-hudaydah', value: 'Al Hudaydah', nameAr: 'الحديدة' },
    ],
  },
  {
    id: 'eg',
    nameEn: 'Egypt',
    nameAr: 'مصر',
    cities: [
      { id: 'eg-cairo', value: 'Cairo', nameAr: 'القاهرة' },
      { id: 'eg-alexandria', value: 'Alexandria', nameAr: 'الإسكندرية' },
      { id: 'eg-giza', value: 'Giza', nameAr: 'الجيزة' },
    ],
  },
  {
    id: 'jo',
    nameEn: 'Jordan',
    nameAr: 'الأردن',
    cities: [
      { id: 'jo-amman', value: 'Amman', nameAr: 'عمان' },
      { id: 'jo-irbid', value: 'Irbid', nameAr: 'إربد' },
      { id: 'jo-zarqa', value: 'Zarqa', nameAr: 'الزرقاء' },
    ],
  },
  {
    id: 'om',
    nameEn: 'Oman',
    nameAr: 'عُمان',
    cities: [
      { id: 'om-muscat', value: 'Muscat', nameAr: 'مسقط' },
      { id: 'om-salalah', value: 'Salalah', nameAr: 'صلالة' },
      { id: 'om-sohar', value: 'Sohar', nameAr: 'صحار' },
    ],
  },
  {
    id: 'qa',
    nameEn: 'Qatar',
    nameAr: 'قطر',
    cities: [
      { id: 'qa-doha', value: 'Doha', nameAr: 'الدوحة' },
      { id: 'qa-al-rayyan', value: 'Al Rayyan', nameAr: 'الريان' },
    ],
  },
  {
    id: 'kw',
    nameEn: 'Kuwait',
    nameAr: 'الكويت',
    cities: [
      { id: 'kw-kuwait-city', value: 'Kuwait City', nameAr: 'مدينة الكويت' },
      { id: 'kw-hawalli', value: 'Hawalli', nameAr: 'حولي' },
    ],
  },
  {
    id: 'bh',
    nameEn: 'Bahrain',
    nameAr: 'البحرين',
    cities: [
      { id: 'bh-manama', value: 'Manama', nameAr: 'المنامة' },
      { id: 'bh-riffa', value: 'Riffa', nameAr: 'الرفاع' },
    ],
  },
  {
    id: 'iq',
    nameEn: 'Iraq',
    nameAr: 'العراق',
    cities: [
      { id: 'iq-baghdad', value: 'Baghdad', nameAr: 'بغداد' },
      { id: 'iq-basra', value: 'Basra', nameAr: 'البصرة' },
      { id: 'iq-erbil', value: 'Erbil', nameAr: 'أربيل' },
    ],
  },
  {
    id: 'lb',
    nameEn: 'Lebanon',
    nameAr: 'لبنان',
    cities: [
      { id: 'lb-beirut', value: 'Beirut', nameAr: 'بيروت' },
      { id: 'lb-tripoli', value: 'Tripoli (Lebanon)', nameAr: 'طرابلس' },
    ],
  },
  {
    id: 'ps',
    nameEn: 'Palestine',
    nameAr: 'فلسطين',
    cities: [
      { id: 'ps-ramallah', value: 'Ramallah', nameAr: 'رام الله' },
      { id: 'ps-gaza', value: 'Gaza', nameAr: 'غزة' },
      { id: 'ps-hebron', value: 'Hebron', nameAr: 'الخليل' },
    ],
  },
  {
    id: 'sy',
    nameEn: 'Syria',
    nameAr: 'سوريا',
    cities: [
      { id: 'sy-damascus', value: 'Damascus', nameAr: 'دمشق' },
      { id: 'sy-aleppo', value: 'Aleppo', nameAr: 'حلب' },
      { id: 'sy-homs', value: 'Homs', nameAr: 'حمص' },
    ],
  },
  {
    id: 'ir',
    nameEn: 'Iran',
    nameAr: 'إيران',
    cities: [
      { id: 'ir-tehran', value: 'Tehran', nameAr: 'طهران' },
      { id: 'ir-isfahan', value: 'Isfahan', nameAr: 'أصفهان' },
      { id: 'ir-shiraz', value: 'Shiraz', nameAr: 'شيراز' },
    ],
  },
  {
    id: 'tr',
    nameEn: 'Turkey',
    nameAr: 'تركيا',
    cities: [
      { id: 'tr-istanbul', value: 'Istanbul', nameAr: 'إسطنبول' },
      { id: 'tr-ankara', value: 'Ankara', nameAr: 'أنقرة' },
      { id: 'tr-izmir', value: 'Izmir', nameAr: 'إزمير' },
    ],
  },
];
