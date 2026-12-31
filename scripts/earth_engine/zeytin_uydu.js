// OliveCast-TR: zeytinlik maskeli aylik uydu indeksleri, ilce bazinda (Google Earth Engine Code Editor)
//
// Ne yapar:
//   1) CORINE 2018 "223 - Zeytinlikler" sinifindan zeytinlik maskesi kurar (100 m).
//   2) Turkiye ilcelerinden (FAO GAUL 2015, seviye 2) icinde yeterli zeytinlik olanlari secer.
//   3) Her yil ve ay (Mart-Ekim) icin bulutlari maskelenmis medyan kompozit alir ve yalniz zeytinlik
//      piksellerinde NDVI, NDMI, parlaklik (+ Sentinel-2'de NDRE) ortalamasini ve gecerli piksel sayisini hesaplar.
//   4) Sonucu CSV olarak Google Drive'a aktarir (Tasks sekmesinden "Run").
//
// Kullanim: asagidaki AYARLAR'i sec, Run'a bas, Console'daki ilce sayisini kontrol et, Tasks > RUN.
// Once SENSOR = 'S2' (2019-2026, 20 m), sonra SENSOR = 'L8' (2013-2026, 30 m; daha uzun gecmis) calistir.
// Her yil ayri bir gorevdir; bir yil hata verirse yalniz o yili tekrar calistir.

// ---------------- AYARLAR ----------------
var SENSOR = 'S2';          // 'S2' (Sentinel-2) ya da 'L8' (Landsat 8/9)
var YIL_BAS = (SENSOR === 'S2') ? 2019 : 2013;
var YIL_SON = 2026;
var AY_BAS = 3, AY_SON = 10; // Mart-Ekim
var MIN_ZEYTIN_PX = 200;     // ilcede en az 200 x 1 ha (100 m piksel) zeytinlik
// -----------------------------------------

var BOLGE = ee.Geometry.Rectangle([25.6, 35.8, 45.0, 42.2]);  // Turkiye kutusu (filtre icin; ilce birlesimi bellegi zorlar)
var zeytin = ee.Image('COPERNICUS/CORINE/V20/100m/2018').select('landcover').eq(223).selfMask();

var ilceler = zeytin.reduceRegions({
    collection: ee.FeatureCollection('FAO/GAUL/2015/level2').filter(ee.Filter.eq('ADM0_NAME', 'Turkey')),
    reducer: ee.Reducer.count().setOutputs(['zeytin_px']),
    scale: 100, tileScale: 4
  })
  .filter(ee.Filter.gte('zeytin_px', MIN_ZEYTIN_PX))
  .map(function (f) {
    var c = f.geometry().centroid(100).coordinates();
    return f.set({lon: c.get(0), lat: c.get(1)})
            .select(['ADM1_NAME', 'ADM2_NAME', 'ADM2_CODE', 'zeytin_px', 'lon', 'lat']);
  });

print('Zeytinlik iceren ilce sayisi', ilceler.size());
print('Ornek ilceler', ilceler.limit(5));
Map.setCenter(28.5, 38.5, 7);
Map.addLayer(zeytin, {palette: ['556b2f']}, 'CORINE zeytinlik');
Map.addLayer(ilceler.style({color: 'ff0000', fillColor: '00000000'}), {}, 'Secilen ilceler');

// ---------- Sentinel-2 ----------
var csPlus = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED');
function s2Koleksiyon(bas, son) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
    .filterBounds(BOLGE)
    .filterDate(bas, son)
    .linkCollection(csPlus, ['cs_cdf'])
    .map(function (img) {
      var r = img.updateMask(img.select('cs_cdf').gte(0.6)).divide(10000);
      return ee.Image.cat([
        r.normalizedDifference(['B8', 'B4']).rename('NDVI'),
        r.normalizedDifference(['B8A', 'B5']).rename('NDRE'),
        r.normalizedDifference(['B8', 'B11']).rename('NDMI'),
        r.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean()).rename('PARLAK')
      ]);
    });
}

// ---------- Landsat 8/9 (Collection 2, Level 2) ----------
function lMaske(img) {
  var qa = img.select('QA_PIXEL');
  var temiz = qa.bitwiseAnd(1 << 1).eq(0)   // genisletilmis bulut
    .and(qa.bitwiseAnd(1 << 3).eq(0))       // bulut
    .and(qa.bitwiseAnd(1 << 4).eq(0));      // golge
  var r = img.select(['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6']).multiply(0.0000275).add(-0.2);
  return ee.Image.cat([
    r.normalizedDifference(['SR_B5', 'SR_B4']).rename('NDVI'),
    r.normalizedDifference(['SR_B5', 'SR_B6']).rename('NDMI'),
    r.select(['SR_B2', 'SR_B3', 'SR_B4']).reduce(ee.Reducer.mean()).rename('PARLAK')
  ]).updateMask(temiz);
}
function lKoleksiyon(bas, son) {
  return ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
    .merge(ee.ImageCollection('LANDSAT/LC09/C02/T1_L2'))
    .filterBounds(BOLGE)
    .filterDate(bas, son)
    .map(lMaske);
}

var koleksiyon = (SENSOR === 'S2') ? s2Koleksiyon : lKoleksiyon;
var OLCEK = (SENSOR === 'S2') ? 20 : 30;
var BANTLAR = (SENSOR === 'S2') ? ['NDVI', 'NDRE', 'NDMI', 'PARLAK'] : ['NDVI', 'NDMI', 'PARLAK'];
var SUTUNLAR = ['ADM1_NAME', 'ADM2_CODE', 'ADM2_NAME', 'zeytin_px', 'lon', 'lat', 'yil', 'ay', 'goruntu_sayisi']
  .concat(BANTLAR.map(function (b) { return b + '_mean'; }), BANTLAR.map(function (b) { return b + '_count'; }));
var reducer = ee.Reducer.mean().combine({reducer2: ee.Reducer.count(), sharedInputs: true});

function ayOzeti(y, m, bolgeler) {
  var bas = ee.Date.fromYMD(y, m, 1);
  var col = koleksiyon(bas, bas.advance(1, 'month'));
  var ozet = col.median().updateMask(zeytin).reduceRegions({
    collection: bolgeler, reducer: reducer, scale: OLCEK, tileScale: 16
  }).map(function (f) {
    return f.set({yil: y, ay: m, goruntu_sayisi: col.size()}).setGeometry(null);
  });
  return ee.FeatureCollection(ee.Algorithms.If(col.size().gt(0), ozet, ee.FeatureCollection([])));
}

function yilOzeti(y) {
  return ee.FeatureCollection(ee.List.sequence(AY_BAS, AY_SON).map(function (m) {
    return ayOzeti(y, m, ilceler);
  })).flatten();
}

// Kontrol: yalniz tek ay ve 3 ilce (tum yillari yazdirmak tarayici bellek sinirini asar)
print('Kontrol: 2022 Mayis, 3 ilce', ayOzeti(2022, 5, ilceler.limit(3)));

// Her yil ayri gorev: Tasks sekmesinde her birinin yanindaki RUN'a bas
for (var y = YIL_BAS; y <= YIL_SON; y++) {
  Export.table.toDrive({
    collection: yilOzeti(y),
    description: 'olivecast_' + SENSOR + '_' + y,
    folder: 'olivecast_ee',
    fileFormat: 'CSV',
    // sutunlar sabit: ilk satir bos ay olsa bile (orn. Mart 2013, Landsat 8 oncesi) ortalamalar dusmesin
    selectors: SUTUNLAR
  });
}
