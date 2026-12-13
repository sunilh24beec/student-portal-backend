import requests
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup

API_URL = "http://192.168.31.64:8000"


class ActivityApp(App):
    def build(self):
        self.token = None
        self.user_role = None
        self.user_id = None

        self.layout = BoxLayout(orientation="vertical", padding=20, spacing=15)

        self.title_label = Label(text="Campus Activity Attendance")
        self.email_input = TextInput(hint_text="Email")
        self.password_input = TextInput(
            hint_text="Password", password=True
        )

        login_button = Button(text="Login", size_hint=(1, 0.15))
        login_button.bind(on_press=self.login)

        self.layout.add_widget(self.title_label)
        self.layout.add_widget(self.email_input)
        self.layout.add_widget(self.password_input)
        self.layout.add_widget(login_button)

        return self.layout

    def show_message(self, title, message):
        popup = Popup(
            title=title,
            content=Label(text=message),
            size_hint=(0.8, 0.4)
        )
        popup.open()

    def login(self, instance):
        try:
            response = requests.post(
                f"{API_URL}/auth/login",
                data={
                    "username": self.email_input.text,
                    "password": self.password_input.text
                },
                timeout=10
            )

            if response.status_code != 200:
                self.show_message("Login failed", response.json().get("detail", "Error"))
                return

            data = response.json()
            self.token = data["access_token"]
            self.user_role = data["role"]
            self.user_id = data["user_id"]

            self.show_message("Success", f"Logged in as {self.user_role}")

            if self.user_role == "student":
                self.show_student_menu()
            else:
                self.show_staff_menu()

        except Exception as error:
            self.show_message("Connection error", str(error))

    def clear_layout(self):
        self.layout.clear_widgets()

    def show_student_menu(self):
        self.clear_layout()

        self.layout.add_widget(Label(text="Student Dashboard"))

        view_events = Button(text="View Available Events", size_hint=(1, 0.15))
        view_events.bind(on_press=self.view_events)

        my_attendance = Button(text="My Attendance", size_hint=(1, 0.15))
        my_attendance.bind(on_press=self.view_attendance)

        logout = Button(text="Logout", size_hint=(1, 0.15))
        logout.bind(on_press=self.logout)

        self.layout.add_widget(view_events)
        self.layout.add_widget(my_attendance)
        self.layout.add_widget(logout)

    def show_staff_menu(self):
        self.clear_layout()

        self.layout.add_widget(Label(text=f"{self.user_role.title()} Dashboard"))

        create_event = Button(text="Create Event", size_hint=(1, 0.15))
        create_event.bind(on_press=self.show_create_event)

        view_events = Button(text="View Events", size_hint=(1, 0.15))
        view_events.bind(on_press=self.view_events)

        logout = Button(text="Logout", size_hint=(1, 0.15))
        logout.bind(on_press=self.logout)

        self.layout.add_widget(create_event)
        self.layout.add_widget(view_events)
        self.layout.add_widget(logout)

    def view_events(self, instance):
        try:
            response = requests.get(
                f"{API_URL}/events",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10
            )

            events = response.json()
            self.clear_layout()
            self.layout.add_widget(Label(text="Available Events"))

            for event in events:
                event_button = Button(
                    text=(
                        f"{event['title']}\n"
                        f"{event['category']} | {event['venue_name']}"
                    ),
                    size_hint=(1, 0.18)
                )
                event_button.bind(
                    on_press=lambda btn, event_id=event["id"]: self.show_event_actions(event_id)
                )
                self.layout.add_widget(event_button)

            back = Button(text="Back", size_hint=(1, 0.12))
            back.bind(on_press=self.back_to_dashboard)
            self.layout.add_widget(back)

        except Exception as error:
            self.show_message("Error", str(error))

    def show_event_actions(self, event_id):
        self.clear_layout()
        self.layout.add_widget(Label(text=f"Event ID: {event_id}"))

        if self.user_role == "student":
            enroll = Button(text="Enroll", size_hint=(1, 0.15))
            enroll.bind(on_press=lambda btn: self.enroll(event_id))

            checkin = Button(text="Check In", size_hint=(1, 0.15))
            checkin.bind(on_press=lambda btn: self.check_in(event_id))

            checkout = Button(text="Check Out", size_hint=(1, 0.15))
            checkout.bind(on_press=lambda btn: self.check_out(event_id))

            self.layout.add_widget(enroll)
            self.layout.add_widget(checkin)
            self.layout.add_widget(checkout)

        back = Button(text="Back", size_hint=(1, 0.12))
        back.bind(on_press=self.view_events)
        self.layout.add_widget(back)

    def enroll(self, event_id):
        try:
            response = requests.post(
                f"{API_URL}/events/{event_id}/enroll",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10
            )

            self.show_message("Enrollment", response.json().get("message", "Done"))

        except Exception as error:
            self.show_message("Error", str(error))

    def check_in(self, event_id):
        self.capture_and_submit(
            event_id,
            "checkin"
        )

    def check_out(self, event_id):
        self.capture_and_submit(
            event_id,
            "checkout"
        )

    def capture_and_submit(self, event_id, action):
        self.clear_layout()
        self.layout.add_widget(Label(text=f"{action.title()} - Select selfie"))

        chooser = FileChooserListView(
            filters=["*.png", "*.jpg", "*.jpeg"]
        )
        self.layout.add_widget(chooser)

        submit = Button(text="Submit", size_hint=(1, 0.15))
        submit.bind(
            on_press=lambda btn: self.submit_face(
                event_id, action, chooser.selection
            )
        )
        self.layout.add_widget(submit)

    def submit_face(self, event_id, action, selected_files):
        if not selected_files:
            self.show_message("Missing photo", "Please select a selfie image")
            return

        # Replace these with real device GPS values.
        latitude = 12.9716
        longitude = 77.5946

        try:
            with open(selected_files[0], "rb") as face_file:
                response = requests.post(
                    f"{API_URL}/attendance/{action}",
                    headers={"Authorization": f"Bearer {self.token}"},
                    data={
                        "event_id": str(event_id),
                        "latitude": str(latitude),
                        "longitude": str(longitude)
                    },
                    files={"live_face": face_file},
                    timeout=30
                )

            if response.status_code == 200:
                self.show_message("Success", response.json().get("message"))
                self.show_student_menu()
            else:
                self.show_message(
                    "Failed",
                    response.json().get("detail", "Request failed")
                )

        except Exception as error:
            self.show_message("Error", str(error))

    def view_attendance(self, instance):
        try:
            response = requests.get(
                f"{API_URL}/attendance/my",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10
            )

            records = response.json()
            self.clear_layout()
            self.layout.add_widget(Label(text="My Attendance"))

            for record in records:
                self.layout.add_widget(
                    Label(
                        text=(
                            f"Event {record['event_id']}: "
                            f"{record['status']}"
                        )
                    )
                )

            back = Button(text="Back", size_hint=(1, 0.12))
            back.bind(on_press=self.show_student_menu)
            self.layout.add_widget(back)

        except Exception as error:
            self.show_message("Error", str(error))

    def show_create_event(self, instance):
        self.clear_layout()
        self.layout.add_widget(Label(text="Create Event"))

        self.event_title = TextInput(hint_text="Event title")
        self.event_category = TextInput(
            hint_text="hackathon / NSS / NCC / other"
        )
        self.event_description = TextInput(hint_text="Description")
        self.event_venue = TextInput(hint_text="Venue name")
        self.event_latitude = TextInput(hint_text="Venue latitude")
        self.event_longitude = TextInput(hint_text="Venue longitude")
        self.event_start = TextInput(hint_text="Start: 2026-11-20T09:00:00")
        self.event_end = TextInput(hint_text="End: 2026-11-20T17:00:00")

        create = Button(text="Create Event", size_hint=(1, 0.15))
        create.bind(on_press=self.create_event)

        for widget in [
            self.event_title, self.event_category,
            self.event_description, self.event_venue,
            self.event_latitude, self.event_longitude,
            self.event_start, self.event_end, create
        ]:
            self.layout.add_widget(widget)

    def create_event(self, instance):
        try:
            response = requests.post(
                f"{API_URL}/events",
                headers={"Authorization": f"Bearer {self.token}"},
                json={
                    "title": self.event_title.text,
                    "description": self.event_description.text,
                    "category": self.event_category.text,
                    "start_time": self.event_start.text,
                    "end_time": self.event_end.text,
                    "venue_name": self.event_venue.text,
                    "latitude": float(self.event_latitude.text),
                    "longitude": float(self.event_longitude.text),
                    "allowed_radius_meters": 150
                },
                timeout=10
            )

            if response.status_code == 200:
                self.show_message("Created", response.json()["message"])
                self.show_staff_menu()
            else:
                self.show_message(
                    "Failed",
                    response.json().get("detail", "Could not create event")
                )

        except Exception as error:
            self.show_message("Error", str(error))

    def back_to_dashboard(self, instance):
        if self.user_role == "student":
            self.show_student_menu()
        else:
            self.show_staff_menu()

    def logout(self, instance):
        self.token = None
        self.user_role = None
        self.user_id = None
        self.clear_layout()
        self.build()


if __name__ == "__main__":
    ActivityApp().run()
