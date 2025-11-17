import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import serial
import serial.tools.list_ports
import threading
import queue
from PIL import Image, ImageTk
import os

import parsers  # Import the new parsers module

class RoundedFrame(tk.Canvas):
    """A canvas that acts like a frame with rounded corners"""
    def __init__(self, master, radius=25, color="white", **kwargs):
        super().__init__(master, **kwargs)
        self.radius = radius
        self.color = color
        self.bind("<Configure>", self._draw_rounded_rect)
        # Parser variables
        self.parser_var = None
        self.parser_status_var = None
        self.current_parser = parsers.parse_hfgs_data  # Default parser
        self.current_view = "raw"  # Track current view
        
    def _draw_rounded_rect(self, event=None):
        self.delete("all")
        width = self.winfo_width()
        height = self.winfo_height()
        
        self.create_rounded_rect(0, 0, width, height, self.radius, fill=self.color, outline="")
    
    def create_rounded_rect(self, x1, y1, x2, y2, radius=25, **kwargs):
        points = [x1+radius, y1,
                 x2-radius, y1,
                 x2, y1,
                 x2, y1+radius,
                 x2, y2-radius,
                 x2, y2,
                 x2-radius, y2,
                 x1+radius, y2,
                 x1, y2,
                 x1, y2-radius,
                 x1, y1+radius,
                 x1, y1]
        
        return self.create_polygon(points, **kwargs, smooth=True)

class ModernButton(ttk.Button):
    """A modern-looking button with rounded corners"""
    def __init__(self, master, **kwargs):
        # The style is now created globally in the SerialMonitor's __init__ method.
        # So we just use it directly.
        super().__init__(master, style="RoundedButton.TButton", **kwargs)

class SerialMonitor:
    def __init__(self, root):
        self.root = root
        self.root.title("Doctor Accu Monitoring")
        self.root.title("Doctor Accu Monitoring")
        self.root.geometry("900x650")
        self.root.minsize(500, 100)
        
        # Set a modern theme
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Configure colors
        self.bg_color = "#f5f7fa"
        self.panel_color = "#ffffff"
        self.accent_color = "#4a7abc"
        self.text_color = "#2c3e50"
        
        self.root.configure(bg=self.bg_color)
        
        # === FIX START ===
        # Define the custom style for the ModernButton here, once.
        self.style.configure("RoundedButton.TButton", 
                              borderwidth=0, 
                              focusthickness=0,
                              focuscolor='none', 
                              padding=(10, 5), 
                              relief="flat", 
                              background=self.accent_color, 
                              foreground="white")
        self.style.map("RoundedButton.TButton", background=[('active', '#5a8bcc')])
        # === FIX END ===
				
        # Serial connection variables
        self.ser = None
        self.is_connected = False
        self.receive_thread = None
        self.stop_thread = False
        self.data_queue = queue.Queue()
        
        # Logo variables
        self.logo_image = None
        self.logo_label = None
        
        self.setup_ui()
        self.refresh_ports()
        
        logo_path =r"C:\PTBEST\DoctorAccu_Software\DoctorAccu Main\DrAccu_Serial_monitor_V1_Final\ALVA_POWER.png"
        
        self.set_custom_logo(logo_path)
        
        self.periodic_data_check()

    def set_custom_logo(self, logo_path):
        """Set your custom logo from the specified path"""
        try:
            if os.path.exists(logo_path):
                image = Image.open(logo_path)
                image = image.resize((200, 60), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(image)
                self.set_logo(photo)
            else:
                self.set_logo(self.get_default_logo())
                messagebox.showwarning("Logo Not Found", 
                                      f"Logo file not found at:\n{logo_path}\nUsing default logo instead.")
        except Exception as e:
            self.set_logo(self.get_default_logo())
            messagebox.showerror("Logo Error", f"Failed to load logo:\n{str(e)}\nUsing default logo instead.")
    
    def get_default_logo(self):
        """Create a default logo if no custom logo is available"""
        try:
            from PIL import Image, ImageDraw
            width, height = 200, 60
            image = Image.new('RGB', (width, height), color='#2c3e50')
            draw = ImageDraw.Draw(image)
            draw.rectangle([10, 10, 50, 50], outline='white', width=2)
            draw.line([30, 10, 30, 50], fill='white', width=1)
            draw.line([10, 30, 50, 30], fill='white', width=1)
            draw.text((60, 20), "ESP Monitor", fill='white')
            return ImageTk.PhotoImage(image)
        except:
            return None
    def setup_auto_scroll_options(self, parent_frame, text_widget):
        """Add auto-scroll checkbox option for a text widget"""
        scroll_frame = ttk.Frame(parent_frame)
        scroll_frame.grid(row=2, column=0, sticky=tk.W, pady=(5, 0))
    
        auto_scroll_var = tk.BooleanVar(value=True)
    
        def toggle_auto_scroll():
            if auto_scroll_var.get():
                text_widget.see(tk.END)
    
        # Store the variable and callback for later use
        if not hasattr(text_widget, 'auto_scroll_var'):
            text_widget.auto_scroll_var = auto_scroll_var
            text_widget.toggle_auto_scroll = toggle_auto_scroll
    
        ttk.Checkbutton(scroll_frame, text="Auto Scroll", variable=auto_scroll_var,
                   command=toggle_auto_scroll).pack(side=tk.LEFT)

    def setup_ui(self):
        # Main grid
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(1, weight=1)

        # Header frame
        header_frame = ttk.Frame(self.root, padding="10")
        header_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E))
        header_frame.columnconfigure(1, weight=1)

        # Logo placeholder
        self.logo_label = ttk.Label(header_frame)
        self.logo_label.grid(row=0, column=0, padx=(0, 15), sticky=tk.W)

        # Connection settings frame
        settings_frame = ttk.Frame(header_frame)
        settings_frame.grid(row=0, column=1, sticky=(tk.E))
        settings_frame.columnconfigure(1, weight=1)
        
        ttk.Label(settings_frame, text="Port:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(settings_frame, textvariable=self.port_var, width=12)
        self.port_combo.grid(row=0, column=1, padx=(0, 5))
        
        self.refresh_btn = ModernButton(settings_frame, text="Refresh", command=self.refresh_ports)
        self.refresh_btn.grid(row=0, column=2, padx=(0, 10))
        
        ttk.Label(settings_frame, text="Baud:").grid(row=0, column=3, sticky=tk.W, padx=(0, 5))
        self.baud_var = tk.StringVar(value="19200")
        baud_combo = ttk.Combobox(settings_frame, textvariable=self.baud_var, width=8, 
                                 values=["9600", "19200", "38400", "57600", "115200"])
        baud_combo.grid(row=0, column=4, padx=(0, 5))
        
        self.connect_btn = ModernButton(settings_frame, text="Connect", command=self.toggle_connection)
        self.connect_btn.grid(row=0, column=5)

        # Main content frame - holds the side menu and content area
        main_content_frame = ttk.Frame(self.root)
        main_content_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), padx=0, pady=0)
        main_content_frame.columnconfigure(1, weight=1)
        main_content_frame.rowconfigure(0, weight=1)

        # Side menu frame
        menu_frame = RoundedFrame(main_content_frame, width=150, radius=15, color=self.panel_color, highlightthickness=0)
        menu_frame.grid(row=0, column=0, sticky=(tk.N, tk.S, tk.W), padx=(0,5))
        menu_frame.grid_propagate(False)
        menu_content = ttk.Frame(menu_frame)
        menu_content.place(x=0, y=0, relwidth=1, relheight=1)

        ttk.Label(menu_content, text="Menu", font=("Helvetica", 14, "bold")).pack(pady=(10, 5))
        ModernButton(menu_content, text="Raw Serial Output", command=lambda: self.show_frame("raw")).pack(fill=tk.X, padx=15, pady=5)
        ModernButton(menu_content, text="Parse Serial Output", command=lambda: self.show_frame("parsed")).pack(fill=tk.X, padx=15, pady=5)
        ModernButton(menu_content, text="Debug", command=lambda: self.show_frame("debug")).pack(fill=tk.X, padx=15, pady=5)

        # Content frame - holds the different views
        self.content_container = ttk.Frame(main_content_frame)
        self.content_container.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.content_container.rowconfigure(0, weight=1)
        self.content_container.columnconfigure(0, weight=1)

        self.frames = {}
        
        # Raw Serial View
        raw_frame = self.create_raw_serial_view(self.content_container)
        self.frames["raw"] = raw_frame
        
        # Parse Serial View
        parsed_frame = self.create_parsed_serial_view(self.content_container)
        self.frames["parsed"] = parsed_frame
        
        # Debug View
        debug_frame = self.create_debug_view(self.content_container)
        self.frames["debug"] = debug_frame

        # Initial view
        self.show_frame("raw")

        # Status bar
        self.status_var = tk.StringVar(value="Disconnected")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E))
    
    def create_raw_serial_view(self, parent):
        frame = ttk.Frame(parent, padding="10")
        frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        output_frame = ttk.LabelFrame(frame, text="Raw Serial Output", padding="5")
        output_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        output_frame.columnconfigure(0, weight=1)
        output_frame.rowconfigure(0, weight=1)
        
        self.raw_output_text = scrolledtext.ScrolledText(output_frame, wrap=tk.WORD)
        self.raw_output_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.raw_output_text.config(state=tk.DISABLED)
        #auto scroll option
        self.setup_auto_scroll_options(output_frame, self.raw_output_text)
		#celar button
        clear_btn = ModernButton(output_frame, text="Clear Output", command=lambda: self.clear_output(self.raw_output_text))
        clear_btn.grid(row=1, column=0, sticky=tk.E, pady=(5, 0))

        input_frame = ttk.Frame(frame)
        input_frame.grid(row=1, column=0, sticky=(tk.W, tk.E))
        input_frame.columnconfigure(1, weight=1)
        
        ttk.Label(input_frame, text="Send:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.input_var = tk.StringVar()
        self.input_entry = ttk.Entry(input_frame, textvariable=self.input_var)
        self.input_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        self.input_entry.bind('<Return>', self.send_data)
        
        self.send_btn = ModernButton(input_frame, text="Send", command=self.send_data)
        self.send_btn.grid(row=0, column=2)
        
        return frame

    def create_parsed_serial_view(self, parent):		
        frame = ttk.Frame(parent, padding="10")
        frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S)) 
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        
        # Parser selection frame
        parser_frame = ttk.LabelFrame(frame, text="Parser Selection", padding="5")
        parser_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(parser_frame, text="Select Parser:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.parser_var = tk.StringVar(value="HFGS")
        hfgs_btn = ttk.Radiobutton(parser_frame, text="HFGS", variable=self.parser_var, value="HFGS", command=lambda: self.set_parser("HFGS"))
        hfgs_btn.pack(side=tk.LEFT, padx=5)
    
        daly_btn = ttk.Radiobutton(parser_frame, text="DALY", variable=self.parser_var, value="DALY", command=lambda: self.set_parser("DALY"))
        daly_btn.pack(side=tk.LEFT, padx=5)		
		
		
        # Add a label to show current parser status
        self.parser_status_var = tk.StringVar(value="Current Parser: HFGS")
        ttk.Label(parser_frame, textvariable=self.parser_status_var).pack(side=tk.LEFT, padx=10)
        
        # Clear button for parsed output
        ModernButton(parser_frame, text="Clear Output", command=lambda: self.clear_output(self.parsed_output_text)).pack(side=tk.RIGHT, padx=5)

        # Create a notebook for tabs
        notebook = ttk.Notebook(frame)
        notebook.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
	
        # Tab 1: Parsed Output
        parsed_tab = ttk.Frame(notebook, padding="5")
        notebook.add(parsed_tab, text="Parsed Data")
        parsed_tab.columnconfigure(0, weight=1)
        parsed_tab.rowconfigure(0, weight=1)
        
        self.parsed_output_text = scrolledtext.ScrolledText(parsed_tab, wrap=tk.WORD, height=15)
        self.parsed_output_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.parsed_output_text.config(state=tk.DISABLED)
	
	    # Add auto-scroll option for parsed output
        self.setup_auto_scroll_options(parsed_tab, self.parsed_output_text)

        # Tab 2: Raw Data (for debugging)
        raw_tab = ttk.Frame(notebook, padding="5")
        notebook.add(raw_tab, text="Raw Data (Debug)")
        raw_tab.columnconfigure(0, weight=1)
        raw_tab.rowconfigure(0, weight=1)
	
        self.parsed_raw_text = scrolledtext.ScrolledText(raw_tab, wrap=tk.WORD, height=15)
        self.parsed_raw_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.parsed_raw_text.config(state=tk.DISABLED)
        
	    # Add auto-scroll option for parsed raw text
        self.setup_auto_scroll_options(raw_tab, self.parsed_raw_text)
        # Tab 3: Parser Info
        info_tab = ttk.Frame(notebook, padding="5")
        notebook.add(info_tab, text="Parser Info")
	
        info_text = """HFGS Parser Information:
        
        Expected Data Format:
      - JSON Payload format : {"id":"forklift_A","bms":"HFGS_v2","time":"1758708496","data":"01040E00B30046000026CC0.....etc"}'
      - Parser look for     : {"data": "hex_string"}
        - Hex string should contain frames starting with:
          * 01040E (long frame - 18 bytes)
          * 010404 (short frame - 9 bytes)

        Parser Output:
        Pack Stats: Voltage, Current, SOC, Highest Cell
        Cell Stats: Lowest Cell Voltage, Temperatures
        Error Stats: Error codes

        If no data appears:
        1. Check if raw data is being received in the Raw Serial view
        2. Check the Raw Data tab here to see what's actually being received
        3. Verify the data matches the expected format
        
		
		
        DALY Parser Information:
        
        Expected Data Format:
      - JSON format     : {"id":"forklift_Daly","bms":"Daly","time":"1759400003","data":"A50190080100000075300000E....etc"}
      - Parser look for : "data":"hex string"
      - Hex string should contain frames starting with:
      * 01040E (long frame - 18 bytes)
      * 010404 (short frame - 9 bytes)		


	  

        """
        info_label = ttk.Label(info_tab, text=info_text, justify=tk.LEFT)
        info_label.pack(anchor=tk.W)
        
        return frame

    def create_debug_view(self, parent):
        frame = ttk.Frame(parent, padding="10")
        frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        ttk.Label(frame, text="Debug Panel (Coming Soon)", font=("Helvetica", 16)).pack(expand=True)
        
        return frame

    def show_frame(self, view_name):
        """Show the selected frame and hide others"""
        frame = self.frames[view_name]
        frame.tkraise()
        self.current_view = view_name
        self.clear_output(self.raw_output_text)
        self.clear_output(self.parsed_output_text)

    def set_parser(self, parser_name):
        """Set the active parser method"""
        self.parser_var.set(parser_name)
        self.parser_status_var.set(f"Current Parser: {parser_name}")
    
        if parser_name == "HFGS":
            self.current_parser = parsers.parse_hfgs_data
        elif parser_name == "DALY":
            self.current_parser = parsers.parse_daly_data
    
        # Clear previous output
        self.clear_output(self.parsed_output_text)
        self.clear_output(self.parsed_raw_text)
    
        # Add a message showing which parser is active
        self.parsed_output_text.config(state=tk.NORMAL)
        self.parsed_output_text.insert(tk.END, f"=== {parser_name} Parser Active ===\n")
        self.parsed_output_text.config(state=tk.DISABLED)
    
        print(f"Parser set to: {parser_name}")

    def set_logo(self, image):
        """Set the logo image"""
        if image:
            self.logo_image = image
            self.logo_label.config(image=self.logo_image)
    
    def clear_output(self, text_widget):
        """Clear the output text area"""
        text_widget.config(state=tk.NORMAL)
        text_widget.delete(1.0, tk.END)
        text_widget.config(state=tk.DISABLED)
    
    def refresh_ports(self):
        """Refresh the list of available serial ports"""
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.port_combo['values'] = ports
        if ports and not self.port_var.get():
            self.port_var.set(ports[0])
    
    def toggle_connection(self):
        """Connect or disconnect from the serial port"""
        if not self.is_connected:
            self.connect_serial()
        else:
            self.disconnect_serial()
    
    def connect_serial(self):
        """Connect to the selected serial port"""
        port = self.port_var.get()
        baud = self.baud_var.get()
        
        if not port:
            messagebox.showerror("Error", "Please select a serial port")
            return
        
        try:
            self.ser = serial.Serial(port, int(baud), timeout=1)
            self.is_connected = True
            self.connect_btn.config(text="Disconnect")
            self.status_var.set(f"Connected to {port} at {baud} baud")
            
            self.stop_thread = False
            self.receive_thread = threading.Thread(target=self.read_serial_data)
            self.receive_thread.daemon = True
            self.receive_thread.start()
            
        except serial.SerialException as e:
            messagebox.showerror("Connection Error", f"Failed to connect to {port}:\n{str(e)}")
    
    def disconnect_serial(self):
        """Disconnect from the serial port"""
        self.stop_thread = True
        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=1.0)
        
        if self.ser and self.ser.is_open:
            self.ser.close()
        
        self.is_connected = False
        self.connect_btn.config(text="Connect")
        self.status_var.set("Disconnected")
    
    def read_serial_data(self):
        """Read data from serial port in a separate thread"""
        while not self.stop_thread and self.ser and self.ser.is_open:
            try:
                if self.ser.in_waiting > 0:
                    data = self.ser.readline().decode('utf-8', errors='replace')
                    if data:
                        self.data_queue.put(data)
            except (OSError, serial.SerialException):
                break
            except UnicodeDecodeError:
                try:
                    data = self.ser.readline().decode('utf-8', errors='replace')
                    self.data_queue.put(data)
                except:
                    pass
    
    def periodic_data_check(self):
        """Check for new data and update the UI based on the current view"""
        try:
            while True:
                data = self.data_queue.get_nowait()
            
            # Always show raw data in the parsed view's debug tab
                if self.current_view == "parsed":
                    self.parsed_raw_text.config(state=tk.NORMAL)
                    self.parsed_raw_text.insert(tk.END, f"{data}")
                    # Auto-scroll if enabled
                    if hasattr(self.parsed_raw_text, 'auto_scroll_var') and self.parsed_raw_text.auto_scroll_var.get():
                        self.parsed_raw_text.see(tk.END)
                    self.parsed_raw_text.config(state=tk.DISABLED)
            
                if self.current_view == "raw":
                    # Show raw data in raw view
                    self.raw_output_text.config(state=tk.NORMAL)
                    self.raw_output_text.insert(tk.END, data)
                    if hasattr(self.raw_output_text, 'auto_scroll_var') and self.raw_output_text.auto_scroll_var.get():
                        self.raw_output_text.see(tk.END)
                    self.raw_output_text.config(state=tk.DISABLED)
                
                elif self.current_view == "parsed":
                    # Parse and show parsed data
                    print(f"Data received in parsed view: {repr(data)}")
                
                    # Determine which parser to use
                    parser_name = self.parser_var.get()
                    if parser_name == "HFGS":
                        parser_func = parsers.parse_hfgs_data
                    else:  # DALY
                        parser_func = parsers.parse_daly_data
                
                    try:
                        parsed_output = parser_func(data)
                        print(f"Parser returned: {repr(parsed_output)}")
                        
                        self.parsed_output_text.config(state=tk.NORMAL)
						
                        if parsed_output:
                            self.parsed_output_text.insert(tk.END, parsed_output + "\n")
                            # Auto-scroll if enabled
                            if hasattr(self.parsed_output_text, 'auto_scroll_var') and self.parsed_output_text.auto_scroll_var.get():
                                self.parsed_output_text.see(tk.END)
                            self.parsed_output_text.config(state=tk.DISABLED)
                            print("Parsing successful.")
							
                        else:    
                            # Show why parsing failed
                            self.parsed_output_text.config(state=tk.NORMAL)
                            self.parsed_output_text.insert(tk.END, f"Parser returned no output for: {data.strip()}\n")
                            if hasattr(self.parsed_output_text, 'auto_scroll_var') and self.parsed_output_text.auto_scroll_var.get():
                                self.parsed_output_text.see(tk.END)
                            print("Parser returned no output.")

                        self.parsed_output_text.config(state=tk.DISABLED)

                        
                    except Exception as e:
                        error_msg = f"Parsing error: {str(e)}\n"
                        print(error_msg)
                        self.parsed_output_text.config(state=tk.NORMAL)
                        self.parsed_output_text.insert(tk.END, error_msg)
                        if hasattr(self.parsed_output_text, 'auto_scroll_var') and self.parsed_output_text.auto_scroll_var.get():
                            self.parsed_output_text.see(tk.END)
                        self.parsed_output_text.config(state=tk.DISABLED)
                    
        except queue.Empty:
            pass
    
        self.root.after(100, self.periodic_data_check)
    
    def send_data(self, event=None):
        """Send data to the serial port"""
        if not self.is_connected or not self.ser or not self.ser.is_open:
            messagebox.showwarning("Not Connected", "Not connected to any serial port")
            return
        
        data = self.input_var.get()
        if data:
            try:
                if not data.endswith('\n'):
                    data += '\n'
                self.ser.write(data.encode())
                self.input_var.set("")
            except serial.SerialException:
                messagebox.showerror("Error", "Failed to send data")
    
    def on_closing(self):
        """Handle application closing"""
        self.disconnect_serial()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = SerialMonitor(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
	