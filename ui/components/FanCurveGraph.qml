import QtQuick
import "../core"

Item {
    id: root

    property var points: [
        { temp: 45, pwm: 15 },
        { temp: 55, pwm: 35 },
        { temp: 63, pwm: 62 },
        { temp: 70, pwm: 95 },
        { temp: 76, pwm: 132 },
        { temp: 82, pwm: 175 },
        { temp: 88, pwm: 218 },
        { temp: 95, pwm: 255 }
    ]
    property var ghostPoints: []
    property real currentTemp: 48
    property int currentRpm: 0
    property bool interactive: true
    property string curveLabel: "CPU"

    signal curveEdited(var newPoints)

    implicitWidth: 620
    implicitHeight: 280

    readonly property real padLeft: 48
    readonly property real padRight: 20
    readonly property real padTop: 22
    readonly property real padBottom: 34
    readonly property real minTemp: 30
    readonly property real maxTemp: 100

    property int draggingIndex: -1
    property int hoveredIndex: -1

    function plotW() { return Math.max(10, width - padLeft - padRight); }
    function plotH() { return Math.max(10, height - padTop - padBottom); }

    function tempToX(t) {
        return padLeft + ((t - minTemp) / (maxTemp - minTemp)) * plotW();
    }
    function pwmToY(p) {
        return padTop + (1.0 - (p / 255.0)) * plotH();
    }
    function xToTemp(x) {
        return Math.round(minTemp + ((x - padLeft) / plotW()) * (maxTemp - minTemp));
    }
    function yToPwm(y) {
        return Math.round((1.0 - (y - padTop) / plotH()) * 255.0);
    }

    function clonePoints(src) {
        const out = [];
        for (let i = 0; i < src.length; ++i)
            out.push({ temp: Number(src[i].temp), pwm: Number(src[i].pwm) });
        return out;
    }

    function updatePoint(idx, rawTemp, rawPwm) {
        if (!points || idx < 0 || idx >= points.length)
            return;
        const next = clonePoints(points);
        let t = Math.max(30, Math.min(100, rawTemp));
        let p = Math.max(0, Math.min(255, rawPwm));

        if (idx > 0) {
            t = Math.max(next[idx - 1].temp, t);
            p = Math.max(next[idx - 1].pwm, p);
        }
        if (idx < next.length - 1) {
            t = Math.min(next[idx + 1].temp, t);
            p = Math.min(next[idx + 1].pwm, p);
        }
        if (idx === next.length - 1) {
            const minTop = t >= 90 ? 180 : 153;
            p = Math.max(minTop, p);
        }

        next[idx] = { temp: t, pwm: p };
        root.points = next;
        canvas.requestPaint();
        root.curveEdited(next);
    }

    onPointsChanged: canvas.requestPaint()
    onGhostPointsChanged: canvas.requestPaint()
    onCurrentTempChanged: canvas.requestPaint()
    onInteractiveChanged: canvas.requestPaint()
    onWidthChanged: canvas.requestPaint()
    onHeightChanged: canvas.requestPaint()

    Connections {
        target: Theme
        function onPrimaryChanged() { canvas.requestPaint(); }
        function onSurfaceContainerChanged() { canvas.requestPaint(); }
        function onOutlineVariantChanged() { canvas.requestPaint(); }
    }

    Canvas {
        id: canvas
        anchors.fill: parent
        antialiasing: true

        onPaint: {
            const ctx = getContext("2d");
            ctx.clearRect(0, 0, width, height);

            const pw = root.plotW();
            const ph = root.plotH();
            const left = root.padLeft;
            const top = root.padTop;

            // Subtle rounded background grid area
            ctx.fillStyle = Qt.alpha(Theme.surfaceContainerLow, 0.85);
            ctx.beginPath();
            ctx.roundedRect(left, top, pw, ph, 12, 12);
            ctx.fill();

            // Grid lines & labels
            ctx.strokeStyle = Qt.alpha(Theme.outlineVariant, 0.35);
            ctx.lineWidth = 1;
            ctx.fillStyle = Theme.m3onSurfaceVariant.toString();
            ctx.font = "11px " + Theme.fontMono;

            // Horizontal PWM% lines (0, 25, 50, 75, 100)
            for (let pct = 0; pct <= 100; pct += 25) {
                const y = root.pwmToY(pct * 2.55);
                ctx.beginPath();
                ctx.moveTo(left, y);
                ctx.lineTo(left + pw, y);
                ctx.stroke();
                ctx.textAlign = "right";
                ctx.textBaseline = "middle";
                ctx.fillText(pct + "%", left - 8, y);
            }

            // Vertical Temp lines (30..100 step 10)
            for (let deg = 30; deg <= 100; deg += 10) {
                const x = root.tempToX(deg);
                ctx.beginPath();
                ctx.moveTo(x, top);
                ctx.lineTo(x, top + ph);
                ctx.stroke();
                ctx.textAlign = "center";
                ctx.textBaseline = "top";
                ctx.fillText(deg + "°", x, top + ph + 8);
            }

            // Ghost secondary curve (if provided)
            if (root.ghostPoints && root.ghostPoints.length === 8) {
                ctx.save();
                ctx.strokeStyle = Qt.alpha(Theme.secondary, 0.35);
                ctx.lineWidth = 2;
                ctx.setLineDash([5, 5]);
                ctx.beginPath();
                for (let i = 0; i < root.ghostPoints.length; ++i) {
                    const gx = root.tempToX(root.ghostPoints[i].temp);
                    const gy = root.pwmToY(root.ghostPoints[i].pwm);
                    if (i === 0) ctx.moveTo(gx, gy);
                    else ctx.lineTo(gx, gy);
                }
                ctx.stroke();
                ctx.restore();
            }

            // Active curve fill & stroke
            if (root.points && root.points.length > 0) {
                const pts = root.points;
                const grad = ctx.createLinearGradient(0, top, 0, top + ph);
                grad.addColorStop(0, Qt.alpha(Theme.primary, root.interactive ? 0.38 : 0.18).toString());
                grad.addColorStop(1, Qt.alpha(Theme.primary, 0.02).toString());

                ctx.beginPath();
                ctx.moveTo(root.tempToX(root.minTemp), top + ph);
                ctx.lineTo(root.tempToX(root.minTemp), root.pwmToY(pts[0].pwm));
                for (let i = 0; i < pts.length; ++i)
                    ctx.lineTo(root.tempToX(pts[i].temp), root.pwmToY(pts[i].pwm));
                ctx.lineTo(root.tempToX(root.maxTemp), root.pwmToY(pts[pts.length - 1].pwm));
                ctx.lineTo(root.tempToX(root.maxTemp), top + ph);
                ctx.closePath();
                ctx.fillStyle = grad;
                ctx.fill();

                ctx.beginPath();
                ctx.moveTo(root.tempToX(root.minTemp), root.pwmToY(pts[0].pwm));
                for (let i = 0; i < pts.length; ++i)
                    ctx.lineTo(root.tempToX(pts[i].temp), root.pwmToY(pts[i].pwm));
                ctx.lineTo(root.tempToX(root.maxTemp), root.pwmToY(pts[pts.length - 1].pwm));
                ctx.strokeStyle = root.interactive ? Theme.primary.toString() : Qt.alpha(Theme.primary, 0.5).toString();
                ctx.lineWidth = 3;
                ctx.lineJoin = "round";
                ctx.lineCap = "round";
                ctx.stroke();

                // Live temperature vertical indicator
                if (root.currentTemp >= root.minTemp && root.currentTemp <= root.maxTemp) {
                    const cx = root.tempToX(root.currentTemp);
                    ctx.save();
                    ctx.strokeStyle = Qt.alpha(Theme.tertiary, 0.65);
                    ctx.lineWidth = 1.5;
                    ctx.setLineDash([3, 3]);
                    ctx.beginPath();
                    ctx.moveTo(cx, top);
                    ctx.lineTo(cx, top + ph);
                    ctx.stroke();
                    ctx.restore();

                    // Live badge at top
                    ctx.fillStyle = Theme.tertiaryContainer.toString();
                    ctx.beginPath();
                    ctx.roundedRect(Math.min(left + pw - 64, Math.max(left, cx - 32)), top + 4, 64, 20, 10, 10);
                    ctx.fill();
                    ctx.fillStyle = Theme.m3onTertiaryContainer.toString();
                    ctx.font = "bold 10px " + Theme.fontMono;
                    ctx.textAlign = "center";
                    ctx.textBaseline = "middle";
                    ctx.fillText(Math.round(root.currentTemp) + "°C", Math.min(left + pw - 32, Math.max(left + 32, cx)), top + 14);
                }

                // Control handles
                for (let i = 0; i < pts.length; ++i) {
                    const px = root.tempToX(pts[i].temp);
                    const py = root.pwmToY(pts[i].pwm);
                    const active = (i === root.draggingIndex || i === root.hoveredIndex);
                    const r = active ? 8.5 : 6;

                    if (active) {
                        ctx.beginPath();
                        ctx.arc(px, py, 14, 0, Math.PI * 2);
                        ctx.fillStyle = Qt.alpha(Theme.primary, 0.22);
                        ctx.fill();
                    }

                    ctx.beginPath();
                    ctx.arc(px, py, r, 0, Math.PI * 2);
                    ctx.fillStyle = active ? Theme.primary.toString() : Theme.surfaceContainer.toString();
                    ctx.fill();
                    ctx.lineWidth = 2.5;
                    ctx.strokeStyle = root.interactive ? Theme.primary.toString() : Theme.outline.toString();
                    ctx.stroke();
                }
            }
        }
    }

    // Dynamic floating tooltip for hovered/dragged point
    Rectangle {
        visible: (root.draggingIndex >= 0 || root.hoveredIndex >= 0) && root.points && root.points.length > 0
        readonly property int activeIdx: root.draggingIndex >= 0 ? root.draggingIndex : root.hoveredIndex
        readonly property var pt: (activeIdx >= 0 && root.points && activeIdx < root.points.length) ? root.points[activeIdx] : ({ temp: 0, pwm: 0 })
        readonly property int pct: Math.round((pt.pwm / 255.0) * 100)

        x: Math.max(root.padLeft, Math.min(root.width - width - 8, root.tempToX(pt.temp) - width / 2))
        y: Math.max(4, root.pwmToY(pt.pwm) - height - 14)
        width: tipText.implicitWidth + 18
        height: 26
        radius: 13
        color: Theme.primaryContainer
        border.width: 1
        border.color: Theme.primary

        Text {
            id: tipText
            anchors.centerIn: parent
            text: "P" + (parent.activeIdx + 1) + " · " + parent.pt.temp + "°C · " + parent.pct + "%"
            font.family: Theme.fontMono
            font.pixelSize: 11
            font.weight: Font.DemiBold
            color: Theme.m3onPrimaryContainer
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: !root.interactive ? Qt.ArrowCursor : (root.draggingIndex >= 0 ? Qt.ClosedHandCursor : (root.hoveredIndex >= 0 ? Qt.OpenHandCursor : Qt.CrossCursor))

        function findNearest(mx, my) {
            if (!root.points) return -1;
            let best = -1;
            let bestDist = 20;
            for (let i = 0; i < root.points.length; ++i) {
                const dx = root.tempToX(root.points[i].temp) - mx;
                const dy = root.pwmToY(root.points[i].pwm) - my;
                const d = Math.sqrt(dx * dx + dy * dy);
                if (d < bestDist) {
                    bestDist = d;
                    best = i;
                }
            }
            return best;
        }

        onPressed: mouse => {
            if (!root.interactive) return;
            const idx = findNearest(mouse.x, mouse.y);
            if (idx >= 0) {
                root.draggingIndex = idx;
                canvas.requestPaint();
            }
        }

        onPositionChanged: mouse => {
            if (!root.interactive) {
                root.hoveredIndex = -1;
                return;
            }
            if (root.draggingIndex >= 0) {
                root.updatePoint(root.draggingIndex, root.xToTemp(mouse.x), root.yToPwm(mouse.y));
            } else {
                const h = findNearest(mouse.x, mouse.y);
                if (h !== root.hoveredIndex) {
                    root.hoveredIndex = h;
                    canvas.requestPaint();
                }
            }
        }

        onReleased: {
            if (root.draggingIndex >= 0) {
                root.draggingIndex = -1;
                canvas.requestPaint();
            }
        }

        onExited: {
            if (root.draggingIndex < 0 && root.hoveredIndex >= 0) {
                root.hoveredIndex = -1;
                canvas.requestPaint();
            }
        }
    }
}
