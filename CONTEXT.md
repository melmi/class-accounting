# Class Accounting

Keeps the accounts of a teacher's weekly classes: who attends, what each session costs, and who has paid.

## Language

**Class**:
A weekly meeting led by the teacher on one topic, either open-ended or with a planned number of sessions. Named `Course` in Python, where `class` is a reserved word.
_Avoid_: Course (on screen and in the API), group

**Session**:
One meeting of a class. Only sessions that are held get a number.
_Avoid_: Class, meeting

**First session number**:
The number given to a class's first session in this app. It is above 1 for a class that was already running.

**Person**:
Someone the accountant has registered. Only a registered person's email address may sign in.
_Avoid_: User, member

**Role**:
What a person is to the classes: accountant, teacher or student. A person can have several.

**Accountant**:
A person who runs the accounts, and for now the only role that can sign in. There is always at least one.
_Avoid_: Admin, collector
