import math
from PySide6.QtCore import Qt, QDateTime, QTimer, Signal, QPoint, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QFont, QLinearGradient, QIcon, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QGridLayout,
    QPlainTextEdit, QSizePolicy, QPushButton, QMenu, QToolButton, QToolTip,
    QWidgetAction,
)
from gui.theme import GlassPanel, Theme, apply_glass_combo_style
from gui.dropdown_menu import apply_dropdown_popup_style
from gui.custom_icons import svg_icon
from gui.engine_3d_panel import Engine3DPanel

TREND_COLORS={"increasing":QColor("#F0A34A"),"decreasing":QColor("#59D6A5"),"stable":QColor("#9CAFC0"),"unavailable":QColor("#AAB9C8")}

# Preserve the aliases already used by this dashboard. Channels without an
# established alias remain identified by their original C-MAPSS column name.
SENSOR_LABELS={
    "sensor_1":"T1", "sensor_2":"T2", "sensor_3":"T3", "sensor_4":"T4",
    "sensor_5":"P1", "sensor_6":"P2", "sensor_7":"P3", "sensor_11":"P4",
    "sensor_8":"S1", "sensor_9":"S2", "sensor_13":"S3", "sensor_14":"S4",
    "sensor_18":"S5", "sensor_19":"S6",
}
SENSOR_COLORS=[
    "#55D9FF", "#FF8A72", "#8FE36B", "#C49BFF", "#FFC857", "#FF6FAE",
    "#55C7A5", "#9AABFF", "#E6A15A", "#63B5FF", "#D78BFF", "#B6D957",
    "#FF9B9B", "#56D6D0", "#C5A3FF", "#E5C36B", "#7ED6A8", "#F08FBF",
    "#83A9E8", "#D3A17B", "#A9D6E5",
]
SENSOR_COLOR_MAP={f"sensor_{i}":QColor(SENSOR_COLORS[i-1]) for i in range(1,22)}


def sensor_display_name(sensor_key):
    return SENSOR_LABELS.get(sensor_key, sensor_key)


def _valid_sensor_points(history, sensor_name):
    points=[]
    for row in history or []:
        try:
            cycle=float(row["cycle"]); value=float(row[sensor_name])
            if math.isfinite(cycle) and math.isfinite(value): points.append((cycle,value))
        except (KeyError,TypeError,ValueError):
            continue
    points.sort(key=lambda point:point[0])
    return points


def classify_sensor_trend(history,sensor_name):
    points=_valid_sensor_points(history,sensor_name)
    if len(points)<3: return "unavailable"
    x_mean=sum(x for x,_ in points)/len(points)
    y_mean=sum(y for _,y in points)/len(points)
    denominator=sum((x-x_mean)**2 for x,_ in points)
    if denominator<=1e-12: return "unavailable"
    slope=sum((x-x_mean)*(y-y_mean) for x,y in points)/denominator
    total_change=slope*(points[-1][0]-points[0][0])
    scale=max(sum(abs(y) for _,y in points)/len(points),1e-12)
    threshold=scale*0.0001
    return "increasing" if total_change>threshold else "decreasing" if total_change < -threshold else "stable"


def _linear_rate(points):
    if len(points)<2: return None
    x_mean=sum(x for x,_ in points)/len(points)
    y_mean=sum(y for _,y in points)/len(points)
    denominator=sum((x-x_mean)**2 for x,_ in points)
    if denominator<=1e-12: return None
    return sum((x-x_mean)*(y-y_mean) for x,y in points)/denominator


class PlaybackSlider(QWidget):
    """Compact custom-painted playback track; not a native QSlider."""
    valueChanged=Signal(int)
    def __init__(self,parent=None):
        super().__init__(parent); self.minimum=0; self.maximum=0; self.value=0; self.dragging=False
        self.setFixedHeight(22); self.setMinimumWidth(80); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def set_range(self,minimum,maximum):
        self.minimum=int(minimum); self.maximum=max(self.minimum,int(maximum)); self.set_value(self.value,emit=False); self.update()
    def set_value(self,value,emit=True):
        value=max(self.minimum,min(self.maximum,int(value)))
        changed=value!=self.value; self.value=value; self.update()
        if changed and emit: self.valueChanged.emit(value)
    def _position(self): return 9, max(10,self.width()-9)
    def _value_at(self,x):
        left,right=self._position(); ratio=max(0.0,min(1.0,(x-left)/max(1,right-left)))
        return round(self.minimum+ratio*(self.maximum-self.minimum))
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        left,right=self._position(); cy=self.height()/2; width=max(1,right-left)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(130,175,205,55)); p.drawRoundedRect(QRectF(left,cy-2,right-left,4),2,2)
        ratio=(self.value-self.minimum)/max(1,self.maximum-self.minimum); current=left+ratio*width
        grad=QLinearGradient(left,0,right,0); grad.setColorAt(0,QColor("#287FA0")); grad.setColorAt(1,QColor("#55D9FF"))
        p.setBrush(grad); p.drawRoundedRect(QRectF(left,cy-2,max(0,current-left),4),2,2)
        p.setBrush(QColor("#D9F8FF")); p.setPen(QPen(QColor("#55D9FF"),2)); p.drawEllipse(QPointF(current,cy),5.2,5.2)
        p.end()
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton: self.dragging=True; self.set_value(self._value_at(event.position().x()))
    def mouseMoveEvent(self,event):
        if self.dragging: self.set_value(self._value_at(event.position().x()))
    def mouseReleaseEvent(self,event): self.dragging=False


class CycleRangeSlider(QWidget):
    """Custom dual-handle cycle-window selector."""
    rangeChanged=Signal(int,int)
    def __init__(self,parent=None):
        super().__init__(parent); self.minimum=0; self.maximum=0; self.low=0; self.high=0; self.active_handle="low"
        self.setFixedHeight(24); self.setMinimumWidth(100); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def set_range(self,minimum,maximum):
        self.minimum=int(minimum); self.maximum=max(self.minimum,int(maximum)); self.low=self.minimum; self.high=self.maximum; self.update()
    def _x(self,value):
        left,right=9,max(10,self.width()-9); return left+(value-self.minimum)/max(1,self.maximum-self.minimum)*(right-left)
    def _value(self,x):
        left,right=9,max(10,self.width()-9); ratio=max(0,min(1,(x-left)/max(1,right-left)))
        return round(self.minimum+ratio*(self.maximum-self.minimum))
    def set_values(self,low,high,emit=True):
        low=max(self.minimum,min(self.maximum,int(low))); high=max(self.minimum,min(self.maximum,int(high)))
        if low>high: low,high=high,low
        changed=(low,high)!=(self.low,self.high); self.low,self.high=low,high; self.update()
        if changed and emit: self.rangeChanged.emit(low,high)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); cy=self.height()/2
        left,right=9,max(10,self.width()-9); x1=self._x(self.low); x2=self._x(self.high)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(130,175,205,48)); p.drawRoundedRect(QRectF(left,cy-2,right-left,4),2,2)
        p.setBrush(QColor("#278EAA")); p.drawRoundedRect(QRectF(x1,cy-2,max(0,x2-x1),4),2,2)
        for x in (x1,x2):
            p.setBrush(QColor("#D9F8FF")); p.setPen(QPen(QColor("#55D9FF"),2)); p.drawEllipse(QPointF(x,cy),5.2,5.2)
        p.end()
    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton: return
        x=event.position().x(); self.active_handle="low" if abs(x-self._x(self.low))<=abs(x-self._x(self.high)) else "high"
        self._move_handle(x)
    def mouseMoveEvent(self,event):
        if event.buttons() & Qt.MouseButton.LeftButton: self._move_handle(event.position().x())
    def _move_handle(self,x):
        value=self._value(x)
        if self.active_handle=="low": self.set_values(min(value,self.high),self.high)
        else: self.set_values(self.low,max(value,self.low))


class SensorTrendWidget(QWidget):
    pointHovered=Signal(str,float,float)
    def __init__(self,parent=None):
        super().__init__(parent); self.history=[]; self.sensor_name=None; self.mode="single"
        self.points=[]; self.series={}; self.range_low=None; self.range_high=None; self.playback_cycle=None
        self.setMinimumHeight(125); self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True); self._plot_rect=QRectF(); self._last_hover=None
    def set_view(self,history,sensor_name,mode,range_low,range_high,playback_cycle):
        self.history=list(history or []); self.sensor_name=sensor_name; self.mode=mode
        self.range_low=range_low; self.range_high=range_high; self.playback_cycle=playback_cycle
        self.points=_valid_sensor_points(self.history,sensor_name) if sensor_name else []
        self.series={}
        if mode=="all":
            for index in range(1,22):
                key=f"sensor_{index}"; pts=_valid_sensor_points(self.history,key)
                pts=[(x,y) for x,y in pts if (range_low is None or x>=range_low) and (range_high is None or x<=range_high)]
                if len(pts)>=2:
                    values=[y for _,y in pts]; lo=min(values); hi=max(values); span=hi-lo
                    normalized=[(x,0.5 if abs(span)<1e-12 else (y-lo)/span) for x,y in pts]
                    self.series[key]=(pts,normalized)
        self.update()
    def _visible_points(self,points):
        if self.playback_cycle is None: return points
        return [(x,y) for x,y in points if x<=self.playback_cycle]
    def _map_point(self,x,y,xmin,xmax,ymin,ymax,rect):
        px=rect.left()+(x-xmin)/max(1e-12,xmax-xmin)*rect.width()
        py=rect.bottom()-(y-ymin)/max(1e-12,ymax-ymin)*rect.height()
        return QPointF(px,py)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(self.rect()).adjusted(43,12,-14,-26); self._plot_rect=rect
        p.setPen(QPen(QColor(120,165,195,38),1,Qt.PenStyle.DashLine))
        for i in range(5):
            y=rect.top()+i*rect.height()/4; p.drawLine(QPointF(rect.left(),y),QPointF(rect.right(),y))
        if not self.history:
            p.setPen(QColor("#91A9BC")); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,"Select an engine to load recorded sensor measurements"); p.end(); return
        if self.mode=="all":
            all_points=[pt for raw,_ in self.series.values() for pt in raw]
            if not all_points:
                p.setPen(QColor("#91A9BC")); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,"No valid sensor observations in this cycle range"); p.end(); return
            x_min=min(x for x,_ in all_points); x_max=max(x for x,_ in all_points)
            y_min,y_max=0.0,1.0
            for key,(raw,norm) in self.series.items():
                visible=self._visible_points(norm)
                if len(visible)<2: continue
                path=QPainterPath()
                for i,(x,y) in enumerate(visible):
                    point=self._map_point(x,y,x_min,x_max,y_min,y_max,rect)
                    if i==0: path.moveTo(point)
                    else: path.lineTo(point)
                color=SENSOR_COLOR_MAP[key]; pen=QPen(color,1.45); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen); p.drawPath(path)
            p.setPen(QColor("#AFC4D5")); p.setFont(QFont("Segoe UI",8)); p.drawText(2,rect.top()+5,"1.0"); p.drawText(2,rect.bottom(),"0.0")
        else:
            pts=[(x,y) for x,y in self.points if (self.range_low is None or x>=self.range_low) and (self.range_high is None or x<=self.range_high)]
            visible=self._visible_points(pts)
            if len(pts)<2:
                p.setPen(QColor("#91A9BC")); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,"Insufficient recorded observations for this sensor"); p.end(); return
            x_min=pts[0][0]; x_max=pts[-1][0]; values=[y for _,y in pts]; y_min=min(values); y_max=max(values)
            if abs(y_max-y_min)<1e-12: pad=max(abs(y_max)*0.02,0.01)
            else: pad=(y_max-y_min)*0.08
            y_min-=pad; y_max+=pad
            if len(visible)>=2:
                path=QPainterPath()
                for i,(x,y) in enumerate(visible):
                    point=self._map_point(x,y,x_min,x_max,y_min,y_max,rect)
                    if i==0: path.moveTo(point)
                    else: path.lineTo(point)
                color=SENSOR_COLOR_MAP.get(self.sensor_name,QColor("#55D9FF")); pen=QPen(color,2.2); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen); p.drawPath(path)
                last=visible[-1]; point=self._map_point(last[0],last[1],x_min,x_max,y_min,y_max,rect)
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(color); p.drawEllipse(point,4,4)
            p.setPen(QColor("#AFC4D5")); p.setFont(QFont("Segoe UI",8)); p.drawText(2,rect.top()+5,f"{y_max:.3g}"); p.drawText(2,rect.bottom(),f"{y_min:.3g}")
        xlo=self.range_low if self.range_low is not None else (min(x for x,_ in all_points) if self.mode=="all" else (self.points[0][0] if self.points else 0))
        xhi=self.range_high if self.range_high is not None else (max(x for x,_ in all_points) if self.mode=="all" else (self.points[-1][0] if self.points else 0))
        p.setPen(QColor("#AFC4D5")); p.setFont(QFont("Segoe UI",8)); p.drawText(int(rect.left()),self.height()-5,f"Cycle {int(xlo)}"); p.drawText(int(rect.right())-65,self.height()-5,f"Cycle {int(xhi)}")
        p.end()
    def mouseMoveEvent(self,event):
        if not self._plot_rect.contains(event.position()): return
        if self.mode=="all":
            all_points=[point for raw,_ in self.series.values() for point in raw]
            if not all_points: return
            x_min=min(x for x,_ in all_points); x_max=max(x for x,_ in all_points)
            candidates=[]
            for key,(raw,normalized) in self.series.items():
                for (cycle,value),(_,scaled) in zip(raw,normalized):
                    if self.range_low is not None and cycle<self.range_low: continue
                    if self.range_high is not None and cycle>self.range_high: continue
                    if self.playback_cycle is not None and cycle>self.playback_cycle: continue
                    point=self._map_point(cycle,scaled,x_min,x_max,0.0,1.0,self._plot_rect)
                    distance=math.hypot(point.x()-event.position().x(),point.y()-event.position().y())
                    candidates.append((distance,key,cycle,value))
        else:
            if len(self.points)<2: return
            pts=[(x,y) for x,y in self.points if (self.range_low is None or x>=self.range_low) and (self.range_high is None or x<=self.range_high) and (self.playback_cycle is None or x<=self.playback_cycle)]
            if len(pts)<2: return
            x_min=pts[0][0]; x_max=pts[-1][0]; values=[y for _,y in pts]
            y_min=min(values); y_max=max(values)
            pad=max(abs(y_max)*0.02,0.01) if abs(y_max-y_min)<1e-12 else (y_max-y_min)*0.08
            y_min-=pad; y_max+=pad
            candidates=[]
            for cycle,value in pts:
                point=self._map_point(cycle,value,x_min,x_max,y_min,y_max,self._plot_rect)
                distance=math.hypot(point.x()-event.position().x(),point.y()-event.position().y())
                candidates.append((distance,self.sensor_name,cycle,value))
        if not candidates: return
        distance,key,actual_cycle,value=min(candidates,key=lambda item:item[0])
        if distance>13: return
        label=sensor_display_name(key)
        QToolTip.showText(self.mapToGlobal(event.position().toPoint()),f"{label}  ·  Cycle {actual_cycle:g}  ·  Value {value:.6g}",self)
        marker=(key,actual_cycle,value)
        if marker!=self._last_hover:
            self._last_hover=marker
            self.pointHovered.emit(key,actual_cycle,value)
    def leaveEvent(self,event): self._last_hover=None


class SensorTrendPanel(GlassPanel):
    def __init__(self,parent=None):
        super().__init__(parent); self.history=[]; self.mode="single"; self.sensor_keys=[f"sensor_{i}" for i in range(1,22)]; self.available_sensor_keys=set()
        self.cycle_min=0; self.cycle_max=0; self.range_low=0; self.range_high=0; self.playback_cycle=0
        self._updating=False
        self.play_timer=QTimer(self); self.play_timer.setInterval(35); self.play_timer.timeout.connect(self._advance_playback)
        layout=QVBoxLayout(self); layout.setContentsMargins(12,8,12,7); layout.setSpacing(4)
        top=QHBoxLayout(); top.setSpacing(5)
        icon=QLabel(); icon.setFixedSize(24,24); icon.setPixmap(svg_icon("intelligence","#69D9FF",23).pixmap(23,23)); icon.setStyleSheet("background:transparent;")
        heading=QLabel("SENSOR TREND ANALYSIS"); heading.setStyleSheet("color:#F1F7FC;font-size:12px;font-weight:900;letter-spacing:.7px;background:transparent;")
        top.addWidget(icon); top.addWidget(heading); top.addStretch()
        self.mode_combo=QComboBox(); self.mode_combo.setFixedWidth(112); self.mode_combo.addItem("T1", "sensor_1")
        self.mode_combo.setStyleSheet("""
            QComboBox { color:#75E5F5; background:rgba(15,67,86,210); border:1px solid rgba(75,190,215,170); border-radius:6px; padding:1px 5px; min-height:19px; font-size:9px; font-weight:800; }
            QComboBox:hover { border-color:#69D9FF; background:rgba(20,83,105,230); }
            QComboBox::drop-down { width:19px; border:0; }
            QComboBox QAbstractItemView { color:#EAF8FF; background:#081D30; selection-background-color:#155778; border:1px solid #39718F; outline:0; padding:1px; }
            QComboBox QAbstractItemView::item { min-height:20px; padding:1px 5px; }
        """)
        apply_dropdown_popup_style(self.mode_combo)
        self.mode_combo.currentIndexChanged.connect(self._selection_changed)
        top.addWidget(self.mode_combo); layout.addLayout(top)
        self.chart=SensorTrendWidget(); layout.addWidget(self.chart,1)
        self.chart.pointHovered.connect(self._point_hovered)
        controls=QHBoxLayout(); controls.setSpacing(6)
        self.play_button=QPushButton("Ⅱ"); self.play_button.setFixedSize(25,21); self.play_button.setToolTip("Pause graph playback")
        self.play_button.setStyleSheet("QPushButton{color:#C9F6FF;background:rgba(23,91,113,170);border:1px solid rgba(85,205,225,150);border-radius:5px;font-size:10px;font-weight:900;} QPushButton:hover{background:rgba(32,120,145,210);}")
        self.play_button.clicked.connect(self._toggle_playback)
        self.play_slider=PlaybackSlider(); self.play_slider.valueChanged.connect(self._playback_scrubbed)
        self.cycle_readout=QLabel("CYCLE —"); self.cycle_readout.setFixedWidth(68); self.cycle_readout.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter); self.cycle_readout.setStyleSheet("color:#9DB9CC;font-size:8px;font-weight:700;background:transparent;")
        controls.addWidget(self.play_button); controls.addWidget(self.play_slider,1); controls.addWidget(self.cycle_readout); layout.addLayout(controls)
        range_row=QHBoxLayout(); range_row.setSpacing(6)
        range_label=QLabel("RANGE"); range_label.setStyleSheet("color:#9DB9CC;font-size:8px;font-weight:800;background:transparent;")
        self.range_readout=QLabel("—  /  —"); self.range_readout.setStyleSheet("color:#9DB9CC;font-size:8px;background:transparent;")
        self.range_slider=CycleRangeSlider(); self.range_slider.rangeChanged.connect(self._range_changed)
        range_row.addWidget(range_label); range_row.addWidget(self.range_slider,1); range_row.addWidget(self.range_readout); layout.addLayout(range_row)
        footer=QHBoxLayout(); footer.setSpacing(5)
        self.metric_labels={}
        for key,title in (("current","CURRENT"),("average","AVERAGE"),("rate","RATE / CYCLE")):
            card=QWidget(); card.setStyleSheet("QWidget{background:rgba(5,24,42,100);border:1px solid rgba(140,190,220,35);border-radius:5px;}")
            card_layout=QVBoxLayout(card); card_layout.setContentsMargins(6,3,6,3); card_layout.setSpacing(1)
            cap=QLabel(title); cap.setStyleSheet("color:#8FAFC4;font-size:7px;font-weight:800;background:transparent;border:0;")
            value=QLabel("—"); value.setStyleSheet("color:#F1F7FC;font-size:10px;font-weight:800;background:transparent;border:0;")
            card_layout.addWidget(cap); card_layout.addWidget(value); footer.addWidget(card,1); self.metric_labels[key]=value
        self.trend_label=QLabel("TREND  —"); self.trend_label.setMinimumWidth(100); self.trend_label.setAlignment(Qt.AlignmentFlag.AlignCenter); self.trend_label.setStyleSheet("color:#AFC4D5;font-size:8px;font-weight:800;background:rgba(5,24,42,100);border:1px solid rgba(140,190,220,35);border-radius:5px;padding:4px;")
        footer.addWidget(self.trend_label); layout.addLayout(footer)
        self.legend_button=QToolButton(); self.legend_button.setText("COLOR KEY  ▾"); self.legend_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.legend_button.setStyleSheet("QToolButton{color:#9ED9E8;background:rgba(12,48,67,155);border:1px solid rgba(90,170,200,80);border-radius:5px;padding:2px 6px;font-size:8px;font-weight:800;} QToolButton::menu-indicator{image:none;}")
        self.legend_menu=QMenu(self); self.legend_button.setMenu(self.legend_menu); self.legend_button.setVisible(False)
        # Put the key on the heading row without consuming a permanent extra panel.
        top.insertWidget(top.count()-1,self.legend_button)
        self.setMinimumHeight(225)
    def _populate_legend(self):
        self.legend_menu.clear()
        for index in range(1,22):
            key=f"sensor_{index}"; color=SENSOR_COLOR_MAP[key]
            pix=QPixmap(12,12); pix.fill(Qt.GlobalColor.transparent); painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(color); painter.drawEllipse(1,1,10,10); painter.end()
            action=self.legend_menu.addAction(QIcon(pix),sensor_display_name(key))
            action.setEnabled(key in self.available_sensor_keys)
    def set_history(self,history):
        self.history=list(history or [])
        keys=set()
        for row in self.history:
            for key in row:
                if key.startswith("sensor_"):
                    try:
                        number=int(key.split("_")[1])
                        if 1<=number<=21: keys.add(key)
                    except ValueError: pass
        self.available_sensor_keys=keys
        self.sensor_keys=[f"sensor_{i}" for i in range(1,22)]
        cycles=sorted({float(row["cycle"]) for row in self.history if "cycle" in row and _is_finite(row.get("cycle"))})
        self.cycle_min=int(cycles[0]) if cycles else 0; self.cycle_max=int(cycles[-1]) if cycles else 0
        self.range_low=self.cycle_min; self.range_high=self.cycle_max; self.playback_cycle=self.cycle_min
        self.mode_combo.blockSignals(True); self.mode_combo.clear()
        for key in self.sensor_keys:
            self.mode_combo.addItem(sensor_display_name(key),key)
            index=self.mode_combo.count()-1
            self.mode_combo.setItemData(index,SENSOR_COLOR_MAP[key],Qt.ItemDataRole.ForegroundRole)
        self.mode_combo.addItem("ALL SENSORS","__all__")
        self.mode_combo.setItemData(self.mode_combo.count()-1,QColor("#75E5F5"),Qt.ItemDataRole.ForegroundRole)
        self.mode_combo.setCurrentIndex(0 if self.sensor_keys else -1); self.mode_combo.blockSignals(False)
        self.range_slider.set_range(self.cycle_min,self.cycle_max)
        self.range_slider.set_values(self.range_low,self.range_high,emit=False)
        self.play_slider.set_range(self.cycle_min,self.cycle_max); self.play_slider.set_value(self.playback_cycle,emit=False)
        self.play_timer.stop(); self.play_button.setText("▶"); self.play_button.setToolTip("Play graph playback")
        self._populate_legend(); self.legend_button.setVisible(False)
        if self.history and self.available_sensor_keys:
            self.play_button.setText("Ⅱ"); self.play_timer.start(); self._refresh_chart()
        else:
            self.play_timer.stop(); self.chart.set_view([],None,"single",None,None,None); self._set_empty_metrics()
        self._update_readouts()
    def _selection_changed(self,index):
        data=self.mode_combo.itemData(index)
        self.mode="all" if data=="__all__" else "single"
        self.legend_button.setVisible(self.mode=="all")
        self._populate_legend(); self._refresh_chart(); self._update_metrics()
    def _refresh_chart(self):
        key=self.mode_combo.currentData() if self.mode_combo.count() else None
        sensor=key if key and key!="__all__" else None
        self.chart.set_view(self.history,sensor,self.mode,self.range_low,self.range_high,self.playback_cycle)
    def _advance_playback(self):
        if self.playback_cycle>=self.range_high:
            self.play_timer.stop(); self.play_button.setText("▶"); self.play_button.setToolTip("Replay graph playback"); return
        span=max(1,self.range_high-self.range_low)
        step=max(1,span//120)
        self.playback_cycle=min(self.range_high,self.playback_cycle+step)
        self.play_slider.set_value(self.playback_cycle,emit=False); self._refresh_chart(); self._update_readouts(); self._update_metrics()
    def _toggle_playback(self):
        if self.play_timer.isActive():
            self.play_timer.stop(); self.play_button.setText("▶"); self.play_button.setToolTip("Resume graph playback")
        else:
            if self.playback_cycle>=self.range_high: self.playback_cycle=self.range_low
            self.play_timer.start(); self.play_button.setText("Ⅱ"); self.play_button.setToolTip("Pause graph playback")
            self.play_slider.set_value(self.playback_cycle,emit=False); self._refresh_chart()
    def _playback_scrubbed(self,value):
        self.play_timer.stop(); self.play_button.setText("▶"); self.playback_cycle=max(self.range_low,min(self.range_high,int(value)))
        self.play_slider.set_value(self.playback_cycle,emit=False); self._refresh_chart(); self._update_readouts(); self._update_metrics()
    def _range_changed(self,low,high):
        self.range_low=int(low); self.range_high=int(high)
        self.range_readout.setText(f"{self.range_low} – {self.range_high}")
        self.playback_cycle=max(self.range_low,min(self.range_high,self.playback_cycle))
        self.play_slider.set_range(self.range_low,self.range_high); self.play_slider.set_value(self.playback_cycle,emit=False)
        self._refresh_chart(); self._update_metrics()
    def _update_readouts(self):
        self.cycle_readout.setText(f"CYCLE {self.playback_cycle}")
        self.range_readout.setText(f"{self.range_low} – {self.range_high}")
    def _metrics_for(self,key):
        points=[(x,y) for x,y in _valid_sensor_points(self.history,key) if self.range_low<=x<=self.range_high and x<=self.playback_cycle]
        if not points: return None,None,None,"unavailable"
        average=sum(y for _,y in points)/len(points); rate=_linear_rate(points)
        current=points[-1][1]; trend=classify_sensor_trend([{"cycle":x,key:y} for x,y in points],key)
        return current,average,rate,trend
    def _point_hovered(self,key,cycle,value): self._update_metrics(key)
    def _update_metrics(self,key=None):
        if key is None:
            data=self.mode_combo.currentData() if self.mode_combo.count() else None
            key=data if data and data!="__all__" else None
        if key is None:
            self._set_empty_metrics(); self.trend_label.setText("TREND  MULTI-SENSOR VIEW"); return
        current,average,rate,trend=self._metrics_for(key)
        self.metric_labels["current"].setText("—" if current is None else f"{current:.4g}")
        self.metric_labels["average"].setText("—" if average is None else f"{average:.4g}")
        self.metric_labels["rate"].setText("—" if rate is None else f"{rate:+.3g}")
        color=TREND_COLORS.get(trend,TREND_COLORS["unavailable"]).name()
        label=trend.upper() if trend!="unavailable" else "INSUFFICIENT DATA"
        self.trend_label.setText(f"{sensor_display_name(key)}  ·  {label}")
        self.trend_label.setStyleSheet(f"color:{color};font-size:8px;font-weight:800;background:rgba(5,24,42,100);border:1px solid rgba(140,190,220,35);border-radius:5px;padding:4px;")
    def _set_empty_metrics(self):
        for label in self.metric_labels.values(): label.setText("—")
        self.trend_label.setText("TREND  —")
        self.trend_label.setStyleSheet("color:#AFC4D5;font-size:8px;font-weight:800;background:rgba(5,24,42,100);border:1px solid rgba(140,190,220,35);border-radius:5px;padding:4px;")


def _is_finite(value):
    try: return math.isfinite(float(value))
    except (TypeError,ValueError): return False


class SensorCategoryIcon(QWidget):
    def __init__(self,category,color=None,parent=None):
        super().__init__(parent); self.category=category
        self.color=QColor(color or "#59D5F2"); self.setFixedSize(25,25)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(QPen(self.color,2)); p.setBrush(Qt.BrushStyle.NoBrush)
        if self.category=="temperature":
            p.drawRoundedRect(10,2,6,15,3,3); p.drawEllipse(7,15,12,12); p.drawLine(13,8,13,20)
        elif self.category=="pressure":
            p.drawArc(3,4,19,19,0,180*16); p.drawLine(12,14,19,7); p.drawLine(4,16,21,16)
        else:
            p.drawArc(3,4,19,19,0,180*16); p.drawLine(12,14,20,7); p.drawEllipse(10,12,4,4)
        p.end()

class SensorTrendIcon(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.trend="unavailable"; self.setFixedSize(16,16)
    def set_trend(self,trend): self.trend=trend; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color=TREND_COLORS.get(self.trend,TREND_COLORS["unavailable"])
        p.setPen(QPen(color,2.2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        if self.trend=="increasing": p.drawLine(3,12,12,3); p.drawLine(7,3,12,3); p.drawLine(12,3,12,8)
        elif self.trend=="decreasing": p.drawLine(3,4,12,13); p.drawLine(7,13,12,13); p.drawLine(12,8,12,13)
        else: p.drawLine(2,8,14,8)
        p.end()

class SensorValuesPanel(GlassPanel):
    SENSOR_GROUPS={
        "TEMPERATURE":{"icon":"temperature","sensors":{"T1":"sensor_1","T2":"sensor_2","T3":"sensor_3","T4":"sensor_4"},"columns":2},
        "PRESSURE":{"icon":"pressure","sensors":{"P1":"sensor_5","P2":"sensor_6","P3":"sensor_7","P4":"sensor_11"},"columns":2},
        "SPEED":{"icon":"speed","sensors":{"S1":"sensor_8","S2":"sensor_9","S3":"sensor_13","S4":"sensor_14","S5":"sensor_18","S6":"sensor_19"},"columns":3},
    }
    def __init__(self,parent=None):
        super().__init__(parent); self.value_labels={}; self.sensor_labels={}; self.trend_icons={}
        layout=QVBoxLayout(self); layout.setContentsMargins(12,10,12,10); layout.setSpacing(8)
        layout.addLayout(make_panel_heading("SENSOR MONITORING"))
        top=QHBoxLayout(); top.setSpacing(8)
        self.temperature_panel=self._create_group_panel("TEMPERATURE",self.SENSOR_GROUPS["TEMPERATURE"])
        self.pressure_panel=self._create_group_panel("PRESSURE",self.SENSOR_GROUPS["PRESSURE"])
        top.addWidget(self.temperature_panel,1); top.addWidget(self.pressure_panel,1); layout.addLayout(top,1)
        self.speed_panel=self._create_group_panel("SPEED",self.SENSOR_GROUPS["SPEED"]); layout.addWidget(self.speed_panel,1)
        self.setMinimumHeight(280)
    def _create_group_panel(self,title,config):
        panel=QWidget(); panel.setObjectName("sensorGroupPanel")
        panel.setStyleSheet("QWidget#sensorGroupPanel { background:rgba(255,255,255,5); border:1px solid rgba(150,195,225,55); border-radius:9px; }")
        layout=QVBoxLayout(panel); layout.setContentsMargins(9,7,9,7); layout.setSpacing(5)
        head=QHBoxLayout(); icon=SensorCategoryIcon(config["icon"])
        label=QLabel(title); label.setStyleSheet("color:#E8F4FC; font-size:10px; font-weight:900; background:transparent; border:0;")
        head.addWidget(icon); head.addWidget(label); head.addStretch(); layout.addLayout(head)
        grid=QGridLayout(); grid.setContentsMargins(2,2,2,2); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(6)
        for index,(short,key) in enumerate(config["sensors"].items()):
            cell=QWidget(); cell.setStyleSheet("background:transparent; border:0;")
            row=QHBoxLayout(cell); row.setContentsMargins(1,1,1,1); row.setSpacing(4)
            trend=SensorTrendIcon(); name=QLabel(short); value=QLabel("--")
            name.setStyleSheet("color:#D9E8F2; font-size:10px; font-weight:700; background:transparent;")
            value.setStyleSheet("color:white; font-size:12px; font-weight:900; background:transparent;")
            row.addWidget(trend); row.addWidget(name); row.addStretch(); row.addWidget(value)
            grid.addWidget(cell,index//config["columns"],index%config["columns"])
            self.trend_icons[key]=trend; self.sensor_labels[key]=name; self.value_labels[key]=value
        layout.addLayout(grid); layout.addStretch()
        return panel
    def set_values(self,sensor_values,history=None):
        sensor_values=sensor_values or {}; history=history or []
        for key,label in self.value_labels.items():
            self.trend_icons[key].set_trend(classify_sensor_trend(history,key))
            try:
                value=float(sensor_values[key])
                label.setText(f"{value:.2f}" if math.isfinite(value) else "--")
            except (KeyError,TypeError,ValueError): label.setText("--")

class PythonConsolePanel(GlassPanel):
    """Read-only diagnostic event log, not a Python REPL."""
    def __init__(self,parent=None):
        super().__init__(parent); layout=QVBoxLayout(self); layout.setContentsMargins(12,10,12,10); layout.setSpacing(7)
        layout.addLayout(make_panel_heading("SYSTEM EVENT LOG"))
        self.output=QPlainTextEdit(); self.output.setReadOnly(True); self.output.setMaximumBlockCount(180)
        self.output.setPlaceholderText("System events appear here.")
        self.output.setStyleSheet("QPlainTextEdit { color:#B9E7C8; background:rgba(2,12,23,170); border:1px solid rgba(130,190,220,65); border-radius:7px; padding:7px; font:10px Consolas; }")
        layout.addWidget(self.output,1); self.setMinimumHeight(170)
    def append_output(self,message,level="INFO"):
        stamp=QDateTime.currentDateTime().toString("HH:mm:ss")
        self.output.appendPlainText(f"[{stamp}] [{str(level).upper()}] {message}")

class DashboardPanel(QWidget):
    message_logged=Signal(str,str)
    def __init__(self,parent=None):
        super().__init__(parent); layout=QVBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(0)
        self.engine_view=Engine3DPanel(); layout.addWidget(self.engine_view,1)
    def set_result(self,result):
        self.log_message(f"Analysis complete: {result.get('subset')} / Engine {result.get('unit_id')} / Cycle {result.get('cycle')} / Predicted RUL {float(result.get('predicted_rul',0)):.2f}")
    def clear(self): self.log_message("Displayed engine selection and measurements reset.")
    def log_message(self,message,level="INFO"): self.message_logged.emit(str(message),str(level))
