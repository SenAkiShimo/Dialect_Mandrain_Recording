import sys
import os
import sounddevice as sd
import wavio
import numpy as np
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QLineEdit, QListWidget, QPushButton, QSplitter, QMessageBox)
from PyQt6.QtCore import Qt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

class WaveformCanvas(FigureCanvas):
    def __init__(self, title, color):
        fig = Figure(figsize=(3, 2), dpi=80)
        self.axes = fig.add_subplot(111)
        self.axes.set_title(title, fontsize=10)
        self.axes.axis('off')
        fig.tight_layout()
        super().__init__(fig)
        self.color = color

    def plot_wave(self, data):
        self.axes.clear()
        if data is not None and len(data) > 0:
            self.axes.plot(data, color=self.color, linewidth=0.5)
        self.axes.axis('off')
        self.draw()

class ShaManRecorder(QWidget):
    def __init__(self):
        super().__init__()
        self.sentences = self.load_sentences()
        self.fs = 44100
        # 核心缓存字典: { row_index: {"SJ": data, "MD": data} }
        self.history_data = {i: {"SJ": None, "MD": None} for i in range(len(self.sentences))}
        
        self.recording_buffer = None
        self.is_recording = False
        self.current_mode = "SJ" 
        self.init_ui()

    def load_sentences(self):
        if os.path.exists("sentences.txt"):
            with open("sentences.txt", "r", encoding="utf-8") as f:
                return [line.strip() for line in f.readlines() if line.strip()]
        return ["示例句子1: 侬好", "示例句子2: 吃饭了么"]

    def init_ui(self):
        self.setWindowTitle("ShaMan Acoustic Pro - 录音与对比系统")
        self.resize(1100, 750)
        main_layout = QVBoxLayout()

        info_layout = QHBoxLayout()
        self.input_id = QLineEdit(placeholderText="代号 (如 S01)"); self.input_id.setText("S01")
        self.input_gender = QLineEdit(placeholderText="性别 (F/M)"); self.input_gender.setText("F")
        self.input_dialect = QLineEdit(placeholderText="方言 (SJ)"); self.input_dialect.setText("SJ")
        self.btn_export = QPushButton("批量导出所有录音")
        self.btn_export.setStyleSheet("background-color: #ff9500; color: white; font-weight: bold;")
        self.btn_export.clicked.connect(self.export_all)
        
        for w in [self.input_id, self.input_gender, self.input_dialect]: info_layout.addWidget(w)
        info_layout.addWidget(self.btn_export)
        main_layout.addLayout(info_layout)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.list_widget = QListWidget()
        self.list_widget.addItems(self.sentences)
        self.list_widget.currentRowChanged.connect(self.on_sentence_changed)
        
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        
        self.label_sentence = QLabel("请选择句子")
        self.label_sentence.setStyleSheet("font-size: 24px; font-weight: bold; margin: 10px; color: #333;")
        self.label_sentence.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # 录音控制
        btn_layout = QHBoxLayout()
        self.btn_start = QPushButton("录音 (R)")
        self.btn_stop = QPushButton("停止 (Space)")
        self.btn_play = QPushButton("播放当前阶段 (P)")
        self.btn_start.clicked.connect(self.start_recording)
        self.btn_stop.clicked.connect(self.stop_recording)
        self.btn_play.clicked.connect(self.play_current)
        btn_layout.addWidget(self.btn_start); btn_layout.addWidget(self.btn_stop); btn_layout.addWidget(self.btn_play)
        
        # 波形对比
        wave_layout = QHBoxLayout()
        self.canvas_sj = WaveformCanvas("方言 (SJ)", "#007AFF")
        self.canvas_md = WaveformCanvas("普通话 (MD)", "#34C759")
        wave_layout.addWidget(self.canvas_sj); wave_layout.addWidget(self.canvas_md)
        
        self.label_status = QLabel("就绪")
        self.label_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        right_layout.addWidget(self.label_sentence)
        right_layout.addLayout(btn_layout)
        right_layout.addLayout(wave_layout)
        right_layout.addWidget(self.label_status)
        
        splitter.addWidget(self.list_widget); splitter.addWidget(right_panel)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter)
        self.setLayout(main_layout)

    def on_sentence_changed(self):
        self.current_mode = "SJ"
        row = self.list_widget.currentRow()
        self.canvas_sj.plot_wave(self.history_data[row]["SJ"])
        self.canvas_md.plot_wave(self.history_data[row]["MD"])
        self.update_display()

    def update_display(self):
        row = self.list_widget.currentRow()
        if row >= 0:
            txt = self.sentences[row]
            tag = "【方言阶段】" if self.current_mode == "SJ" else "【普通话阶段】"
            self.label_sentence.setText(f"{tag}\n{txt}")
            self.label_status.setText(f"当前: {self.current_mode} | 已录制缓存: {'是' if self.history_data[row][self.current_mode] is not None else '否'}")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_R: self.start_recording()
        elif event.key() == Qt.Key.Key_Space: self.stop_recording()
        elif event.key() == Qt.Key.Key_P: self.play_current()
        elif event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter: self.next_step()

    def start_recording(self):
        if self.is_recording: return
        self.is_recording = True
        self.label_status.setText("● 正在录制...")
        self.recording_buffer = sd.rec(int(10 * self.fs), samplerate=self.fs, channels=1)

    def stop_recording(self):
        if not self.is_recording: return
        self.is_recording = False
        sd.stop()
        audio_data = self.recording_buffer[~np.all(self.recording_buffer == 0, axis=1)]
        row = self.list_widget.currentRow()
        self.history_data[row][self.current_mode] = audio_data
        
        if self.current_mode == "SJ": self.canvas_sj.plot_wave(audio_data)
        else: self.canvas_md.plot_wave(audio_data)
        self.update_display()

    def play_current(self):
        row = self.list_widget.currentRow()
        data = self.history_data[row][self.current_mode]
        if data is not None:
            sd.play(data, self.fs)
        else:
            self.label_status.setText("当前阶段没有录音缓存")

    def next_step(self):
        if self.current_mode == "SJ":
            self.current_mode = "MD"
            self.update_display()
        else:
            row = self.list_widget.currentRow()
            if row < self.list_widget.count() - 1:
                self.list_widget.setCurrentRow(row + 1)

    def export_all(self):
        sid = self.input_id.text().strip() or "S01"
        gender = self.input_gender.text().strip() or "F"
        dialect = self.input_dialect.text().strip() or "SJ"
        
        count = 0
        for row, data_dict in self.history_data.items():
            for mode in ["SJ", "MD"]:
                data = data_dict[mode]
                if data is not None:
                    tag = "MD" if mode == "MD" else dialect
                    filename = f"{sid}_{gender}_{tag}_word{row+1:02d}.wav"
                    wavio.write(filename, data, self.fs, sampwidth=2)
                    count += 1
        
        QMessageBox.information(self, "导出成功", f"已成功导出 {count} 个录音文件到当前文件夹。")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    ex = ShaManRecorder()
    ex.show()
    sys.exit(app.exec())
