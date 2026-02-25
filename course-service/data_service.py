from models import Course, CourseCreate

class CourseMockDataService:
    def __init__(self):
        self.courses = [
            Course(id=1, title="Computer Networks", description="Intro to networking", credits=3, instructor="Dr. Smith"),
            Course(id=2, title="Database Systems", description="SQL and NoSQL databases", credits=4, instructor="Dr. Jones"),
            Course(id=3, title="Software Engineering", description="SDLC and methodologies", credits=3, instructor="Dr. Brown"),
        ]
        self.next_id = 4

    def get_all_courses(self):
        return self.courses

    def get_course_by_id(self, course_id: int):
        return next((c for c in self.courses if c.id == course_id), None)

    def add_course(self, course_data: CourseCreate):
        new_course = Course(id=self.next_id, **course_data.model_dump())
        self.courses.append(new_course)
        self.next_id += 1
        return new_course

    def update_course(self, course_id: int, course_data):
        course = self.get_course_by_id(course_id)
        if course:
            for key, value in course_data.model_dump(exclude_unset=True).items():
                setattr(course, key, value)
            return course
        return None

    def delete_course(self, course_id: int):
        course = self.get_course_by_id(course_id)
        if course:
            self.courses.remove(course)
            return True
        return False