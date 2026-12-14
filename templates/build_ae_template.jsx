/*
 * Corporate Animation Pipeline — After Effects Template Builder
 * Совместим с Adobe After Effects CC 2020–2026+ (любая локализация, matchNames).
 *
 * Запуск: File -> Scripts -> Run Script File... -> build_ae_template.jsx
 * Создаёт готовую структуру папок, мастер-композицию доработки AI-видео,
 * 4 сценария без генерации (Блик, Наезд, Свет по двум статикам, Экран)
 * и 3 типовых макета (1x1, 16x9, 9x16) с маркерами хореографии из ae_finishing_guide.md.
 */

(function buildCorporateAnimationTemplate() {
    if (typeof app === "undefined" || !app.project) {
        alert("Запустите этот скрипт внутри Adobe After Effects.");
        return;
    }

    app.beginUndoGroup("Build Corporate Animation Template");

    var proj = app.project;
    var FPS = 30;

    // -------------------------------------------------------------------------
    // Утилиты
    // -------------------------------------------------------------------------
    function ensureFolder(name, parent) {
        var i;
        for (i = 1; i <= proj.numItems; i++) {
            var item = proj.item(i);
            if (item instanceof FolderItem && item.name === name && item.parentFolder === (parent || proj.rootFolder)) {
                return item;
            }
        }
        var f = proj.items.addFolder(name);
        if (parent) {
            f.parentFolder = parent;
        }
        return f;
    }

    function addCompMarker(comp, timeSec, comment, durationSec) {
        var mv = new MarkerValue(comment);
        if (durationSec && durationSec > 0) {
            mv.duration = durationSec;
        }
        comp.markerProperty.setValueAtTime(timeSec, mv);
    }

    function addSlider(layer, name, defaultVal) {
        var fx = layer.property("ADBE Effect Parade").addProperty("ADBE Slider Control");
        fx.name = name;
        fx.property("ADBE Slider Control-0001").setValue(defaultVal);
        return fx;
    }

    function addRectMask(layer, left, top, right, bottom, mode, featherPx) {
        var mask = layer.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
        var shape = new Shape();
        shape.vertices = [[left, top], [right, top], [right, bottom], [left, bottom]];
        shape.closed = true;
        mask.property("ADBE Mask Shape").setValue(shape);
        if (mode) {
            mask.maskMode = mode;
        }
        if (featherPx && featherPx > 0) {
            mask.property("ADBE Mask Feather").setValue([featherPx, featherPx]);
        }
        return mask;
    }

    function addGuideText(comp, textStr, posY, fontSize) {
        var t = comp.layers.addText(textStr);
        t.guideLayer = true;
        t.label = 14; // Cyan
        var td = t.property("ADBE Text Properties").property("ADBE Text Document");
        var doc = td.value;
        doc.fontSize = fontSize || 28;
        doc.fillColor = [0.85, 0.9, 0.95];
        doc.justification = ParagraphJustification.CENTER_JUSTIFY;
        td.setValue(doc);
        t.property("ADBE Transform Group").property("ADBE Position").setValue([comp.width / 2, posY]);
        return t;
    }

    // -------------------------------------------------------------------------
    // 1. Структура папок проекта
    // -------------------------------------------------------------------------
    var fFootage = ensureFolder("01_FOOTAGE");
    ensureFolder("01_STATIC_PNG", fFootage);
    ensureFolder("02_AI_VIDEO_RAW", fFootage);
    ensureFolder("03_BLENDER_RENDER", fFootage);
    ensureFolder("04_LAYOUT_ASSETS", fFootage);

    var fMasters = ensureFolder("02_OBJECT_MASTERS");
    var fNoGen = ensureFolder("03_SCENARIOS_NO_GEN");
    var fLayouts = ensureFolder("04_LAYOUTS");
    ensureFolder("05_EXPORT");

    // -------------------------------------------------------------------------
    // 2. Мастер-композиция доработки генерации (ae_finishing_guide.md, разд. 3)
    // -------------------------------------------------------------------------
    var compMaster = proj.items.addComp("Object_Master_AI_1920x1080", 1920, 1080, 1.0, 5.0, FPS);
    compMaster.parentFolder = fMasters;

    addCompMarker(compMaster, 0.0, "1. Покой (0.3-0.5 с)");
    addCompMarker(compMaster, 0.4, "2. Главное действие");
    addCompMarker(compMaster, 1.2, "3. Второстепенные (свет)");
    addCompMarker(compMaster, 2.5, "4. Покой перед возвратом");
    addCompMarker(compMaster, 3.8, "5. Возврат к кадру 0 (луп)");

    // Проверочные фоны (Guide layers — не попадают в рендер ProRes 4444)
    var bgDark = compMaster.layers.addSolid([0.08, 0.09, 0.11], "CHECK_BG_DARK (Guide)", 1920, 1080, 1.0);
    bgDark.guideLayer = true;
    bgDark.enabled = false;

    var bgLight = compMaster.layers.addSolid([0.95, 0.96, 0.97], "CHECK_BG_LIGHT (Guide)", 1920, 1080, 1.0);
    bgLight.guideLayer = true;
    bgLight.enabled = false;

    // Слой сырого видео из нейросети (заменить через Alt+Drag)
    var aiVideo = compMaster.layers.addSolid([0.2, 0.22, 0.28], "02_AI_VIDEO_RAW (Alt+Drag видео)", 1920, 1080, 1.0);
    aiVideo.label = 9; // Green

    // Исходная статика сверху с вычитающей маской-окном под зону движения
    var staticTop = compMaster.layers.addSolid([0.35, 0.38, 0.44], "01_STATIC_RETURN_TOP (Alt+Drag PNG)", 1920, 1080, 1.0);
    staticTop.label = 11; // Orange
    addRectMask(staticTop, 700, 340, 1220, 740, MaskMode.SUBTRACT, 8);

    // Слой для быстрой проверки совмещения в режиме Difference
    var diffCheck = compMaster.layers.addSolid([0.35, 0.38, 0.44], "CHECK_DIFFERENCE (вкл. для сверки)", 1920, 1080, 1.0);
    diffCheck.blendingMode = BlendingMode.DIFFERENCE;
    diffCheck.guideLayer = true;
    diffCheck.enabled = false;
    diffCheck.label = 1; // Red

    addGuideText(compMaster, "Замените слои 01 и 02 через Alt+Drag | Окно маски на слое 01 открывает зону движения", 80, 26);

    // -------------------------------------------------------------------------
    // 3. Сценарии без генерации (ae_finishing_guide.md, разд. 4)
    // -------------------------------------------------------------------------

    // 3.1 Блик (Shine)
    var compShine = proj.items.addComp("Scenario_01_Blick_Shine", 1920, 1080, 1.0, 4.0, FPS);
    compShine.parentFolder = fNoGen;
    addCompMarker(compShine, 0.4, "Старт блика");
    addCompMarker(compShine, 1.4, "Финиш блика (пауза до 4.0 с)");

    var shineObj = compShine.layers.addSolid([0.25, 0.28, 0.33], "OBJECT_PNG (Alt+Drag)", 800, 800, 1.0);
    shineObj.label = 11;

    var shineBand = compShine.layers.addSolid([1, 1, 1], "SHINE_BAND_ADD", 360, 1600, 1.0);
    shineBand.blendingMode = BlendingMode.ADD;
    shineBand.property("ADBE Transform Group").property("ADBE Opacity").setValue(30);
    shineBand.property("ADBE Transform Group").property("ADBE Rotate Z").setValue(35);

    // Мягкие края блика через размытие
    var shineBlur = shineBand.property("ADBE Effect Parade").addProperty("ADBE Fast Box Blur");
    shineBlur.property("ADBE Fast Box Blur-0001").setValue(90);

    var shinePos = shineBand.property("ADBE Transform Group").property("ADBE Position");
    shinePos.setValueAtTime(0.4, [350, 540]);
    shinePos.setValueAtTime(1.4, [1570, 540]);
    var easeOut = new KeyframeEase(0, 75);
    var easeIn = new KeyframeEase(0, 35);
    shinePos.setTemporalEaseAtKey(1, [easeIn], [easeIn]);
    shinePos.setTemporalEaseAtKey(2, [easeOut], [easeOut]);

    // Копия объекта как Alpha Track Matte для блика (чтобы блик не выходил на фон)
    var shineMatte = compShine.layers.addSolid([0.25, 0.28, 0.33], "OBJECT_ALPHA_MATTE (Alt+Drag PNG)", 800, 800, 1.0);
    shineMatte.enabled = false;
    shineMatte.label = 11;
    try {
        shineBand.setTrackMatte(shineMatte, TrackMatteType.ALPHA);
    } catch (e) {
        // Fallback для старых версий AE (< 23.0): матт стоит прямо над слоем
        shineBand.trackMatteType = TrackMatteType.ALPHA;
    }

    // 3.2 Наезд (Zoom — бесшовный косинус Scale 100->104% + параллакс тени)
    var compZoom = proj.items.addComp("Scenario_02_Naezd_Zoom", 1920, 1080, 1.0, 5.0, FPS);
    compZoom.parentFolder = fNoGen;
    addCompMarker(compZoom, 0.0, "Старт 100%");
    addCompMarker(compZoom, 2.5, "Пик наезда (+4%)");
    addCompMarker(compZoom, 5.0, "Возврат 100% (луп)");

    var zoomCtrl = compZoom.layers.addNull();
    zoomCtrl.name = "ZOOM_CONTROLS";
    zoomCtrl.label = 13; // Yellow
    addSlider(zoomCtrl, "ScaleDelta_pct", 4);
    addSlider(zoomCtrl, "Period_sec", 5);
    addSlider(zoomCtrl, "ShadowRatio", 0.6);

    // Тень под объектом (легкий параллакс масштаба)
    var zoomShadow = compZoom.layers.addSolid([0.05, 0.06, 0.08], "SHADOW_ELLIPSE", 640, 140, 1.0);
    zoomShadow.property("ADBE Transform Group").property("ADBE Position").setValue([960, 880]);
    var shMask = zoomShadow.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
    var oval = new Shape();
    // Простой овал через 4 точки Безье
    oval.vertices = [[320, 20], [600, 70], [320, 120], [40, 70]];
    oval.inTangents = [[-155, 0], [0, -28], [155, 0], [0, 28]];
    oval.outTangents = [[155, 0], [0, 28], [-155, 0], [0, -28]];
    oval.closed = true;
    shMask.property("ADBE Mask Shape").setValue(oval);
    shMask.property("ADBE Mask Feather").setValue([55, 35]);
    zoomShadow.property("ADBE Transform Group").property("ADBE Opacity").setValue(28);

    zoomShadow.property("ADBE Transform Group").property("ADBE Scale").expression =
        'var delta = thisComp.layer("ZOOM_CONTROLS").effect("ScaleDelta_pct")("ADBE Slider Control-0001");\n' +
        'var T = thisComp.layer("ZOOM_CONTROLS").effect("Period_sec")("ADBE Slider Control-0001");\n' +
        'var ratio = thisComp.layer("ZOOM_CONTROLS").effect("ShadowRatio")("ADBE Slider Control-0001");\n' +
        'var k = delta * ratio * (1 - Math.cos(time * 2 * Math.PI / Math.max(T, 0.1))) / 2;\n' +
        '[value[0] + k, value[1] + k];';

    // Объект с бесшовным наездом камеры (Anchor Point в центре объекта/символа)
    var zoomObj = compZoom.layers.addSolid([0.25, 0.28, 0.33], "OBJECT_PNG (Alt+Drag)", 720, 720, 1.0);
    zoomObj.label = 11;
    zoomObj.property("ADBE Transform Group").property("ADBE Scale").expression =
        'var delta = thisComp.layer("ZOOM_CONTROLS").effect("ScaleDelta_pct")("ADBE Slider Control-0001");\n' +
        'var T = thisComp.layer("ZOOM_CONTROLS").effect("Period_sec")("ADBE Slider Control-0001");\n' +
        'var k = delta * (1 - Math.cos(time * 2 * Math.PI / Math.max(T, 0.1))) / 2;\n' +
        '[value[0] + k, value[1] + k];';

    addGuideText(compZoom, "Поставьте Anchor Point объекта в центр внимания | Для линейного наезда отключите expression и поставьте 2 ключа Scale", 80, 24);

    // 3.3 Сигнал и Пульсация по двум статикам (Light Two Statics)
    var compLight = proj.items.addComp("Scenario_03_Light_Two_Statics", 1920, 1080, 1.0, 4.0, FPS);
    compLight.parentFolder = fNoGen;
    addCompMarker(compLight, 0.4, "Загорается полоска");
    addCompMarker(compLight, 0.9, "Отвечает главный символ");
    addCompMarker(compLight, 2.8, "Угасание к кадру 0 (луп)");

    var staticOff = compLight.layers.addSolid([0.18, 0.2, 0.24], "02_STATIC_LIGHT_OFF (Alt+Drag PNG)", 1920, 1080, 1.0);
    staticOff.label = 11;

    var staticOn = compLight.layers.addSolid([0.15, 0.78, 0.48], "01_STATIC_LIGHT_ON_MASKED (Alt+Drag PNG)", 1920, 1080, 1.0);
    staticOn.label = 9;
    addRectMask(staticOn, 760, 420, 1160, 660, MaskMode.ADD, 12);
    var onOp = staticOn.property("ADBE Transform Group").property("ADBE Opacity");
    onOp.setValueAtTime(0.4, 0);
    onOp.setValueAtTime(0.6, 100);
    onOp.setValueAtTime(2.8, 100);
    onOp.setValueAtTime(3.3, 0);

    addGuideText(compLight, "Дублируйте слой 01 под каждую световую зону (полоска -> индикаторы -> главный символ)", 80, 26);

    // 3.4 Экран (Corner Pin + исходные блики стекла сверху)
    var compScreenContent = proj.items.addComp("Screen_Content_Precomp", 1000, 600, 1.0, 5.0, FPS);
    compScreenContent.parentFolder = fNoGen;
    compScreenContent.layers.addSolid([0.07, 0.09, 0.12], "SCREEN_BG", 1000, 600, 1.0);
    addGuideText(compScreenContent, "Поместите сюда фирменную графику экрана (график / цифры / код)", 300, 32);

    var compScreen = proj.items.addComp("Scenario_04_Screen_CornerPin", 1920, 1080, 1.0, 5.0, FPS);
    compScreen.parentFolder = fNoGen;

    var scrBase = compScreen.layers.addSolid([0.25, 0.28, 0.33], "03_OBJECT_BASE (Alt+Drag PNG)", 1920, 1080, 1.0);
    scrBase.label = 11;

    var scrLayer = compScreen.layers.add(compScreenContent);
    scrLayer.name = "02_SCREEN_CONTENT (Corner Pin)";
    scrLayer.label = 9;
    // Screen_Content_Precomp (1000x600) стоит по центру комп-ции 1920x1080 (смещение 460, 240).
    // ADBE Corner Pin принимает локальные координаты самого слоя (0..1000, 0..600):
    var cp = scrLayer.property("ADBE Effect Parade").addProperty("ADBE Corner Pin");
    cp.property("ADBE Corner Pin-0001").setValue([180, 90]);   // Upper Left  -> comp [640, 330]
    cp.property("ADBE Corner Pin-0002").setValue([820, 130]);  // Upper Right -> comp [1280, 370]
    cp.property("ADBE Corner Pin-0003").setValue([180, 490]);  // Lower Left  -> comp [640, 730]
    cp.property("ADBE Corner Pin-0004").setValue([820, 530]);  // Lower Right -> comp [1280, 770]

    var scrGlass = compScreen.layers.addSolid([0.25, 0.28, 0.33], "01_ORIGINAL_GLASS_SCREEN (Screen 25%)", 1920, 1080, 1.0);
    scrGlass.blendingMode = BlendingMode.SCREEN;
    scrGlass.property("ADBE Transform Group").property("ADBE Opacity").setValue(25);
    var glassMask = scrGlass.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
    var glassQuad = new Shape();
    glassQuad.vertices = [[640, 330], [1280, 370], [1280, 770], [640, 730]];
    glassQuad.closed = true;
    glassMask.property("ADBE Mask Shape").setValue(glassQuad);
    glassMask.maskMode = MaskMode.ADD;
    glassMask.property("ADBE Mask Feather").setValue([4, 4]);

    // -------------------------------------------------------------------------
    // 4. Композиции макетов (ae_finishing_guide.md, разд. 5)
    // -------------------------------------------------------------------------
    function buildLayoutComp(name, w, h) {
        var c = proj.items.addComp(name, w, h, 1.0, 6.0, FPS);
        c.parentFolder = fLayouts;

        // Маркеры хореографии (одновременно движется что-то одно)
        addCompMarker(c, 0.0, "1. Фон и паттерн (0.4-0.6 с)");
        addCompMarker(c, 0.5, "2. Появление объекта (0.5-0.7 с)");
        addCompMarker(c, 1.2, "3. Работа объекта (1.0-2.5 с)");
        addCompMarker(c, 3.2, "4. Текст по строкам (0.6-0.8 с)");
        addCompMarker(c, 4.0, "5. Покой (от 1.5 с)");

        // Порядок слоёв снизу вверх: фон -> паттерн -> тень -> объект -> графика -> текст -> логотип
        c.layers.addSolid([0.96, 0.97, 0.98], "07_BACKGROUND", w, h, 1.0);
        var pat = c.layers.addSolid([0.9, 0.92, 0.94], "06_PATTERN_GRID (placeholder)", w, h, 1.0);
        pat.property("ADBE Transform Group").property("ADBE Opacity").setValue(25);

        var objShadow = c.layers.addSolid([0.05, 0.07, 0.1], "05_OBJECT_SHADOW", Math.round(w * 0.45), Math.round(h * 0.1), 1.0);
        objShadow.property("ADBE Transform Group").property("ADBE Opacity").setValue(20);
        objShadow.property("ADBE Transform Group").property("ADBE Position").setValue([w / 2, h * 0.72]);

        var objLayer = c.layers.add(compMaster);
        objLayer.name = "04_OBJECT_MASTER";
        objLayer.label = 9;
        var fitScale = Math.min((w * 0.85) / compMaster.width, (h * 0.65) / compMaster.height) * 100;
        var objScale = objLayer.property("ADBE Transform Group").property("ADBE Scale");
        var objPos = objLayer.property("ADBE Transform Group").property("ADBE Position");
        var objOp = objLayer.property("ADBE Transform Group").property("ADBE Opacity");

        // Вход объекта из ae_finishing_guide.md: прозрачность + подъём 40 px + масштаб 96->100%
        objOp.setValueAtTime(0.5, 0);
        objOp.setValueAtTime(1.1, 100);
        objPos.setValueAtTime(0.5, [w / 2, h * 0.5 + 40]);
        objPos.setValueAtTime(1.1, [w / 2, h * 0.5]);
        objScale.setValueAtTime(0.5, [fitScale * 0.96, fitScale * 0.96]);
        objScale.setValueAtTime(1.1, [fitScale, fitScale]);

        var gfx = c.layers.addNull();
        gfx.name = "03_LINEAR_GRAPHICS_PLACEHOLDER";

        var headline = c.layers.addText("Заголовок продукта");
        headline.name = "02_HEADLINE_TEXT";
        var hDocProp = headline.property("ADBE Text Properties").property("ADBE Text Document");
        var hDoc = hDocProp.value;
        hDoc.fontSize = Math.round(w * 0.052);
        hDoc.fillColor = [0.08, 0.1, 0.13];
        hDoc.justification = ParagraphJustification.LEFT_JUSTIFY;
        hDocProp.setValue(hDoc);
        headline.property("ADBE Transform Group").property("ADBE Position").setValue([w * 0.08, h * 0.16]);

        var logo = c.layers.addNull();
        logo.name = "01_LOGO_PLACEHOLDER";

        return c;
    }

    buildLayoutComp("Layout_1x1_1080", 1080, 1080);
    buildLayoutComp("Layout_16x9_1920", 1920, 1080);
    buildLayoutComp("Layout_9x16_1080", 1080, 1920);

    app.endUndoGroup();

    alert(
        "Шаблон проекта корпоративной анимации собран!\n\n" +
        "Созданы папки: 01_FOOTAGE .. 05_EXPORT,\n" +
        "мастер-композиция Object_Master_AI_1920x1080,\n" +
        "4 сценария без генерации и 3 макета (1x1, 16x9, 9x16).\n\n" +
        "Сохраните проект как шаблон (.aep / .aet) через File -> Save As."
    );
})();
