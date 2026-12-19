from backend.repositories.applications import ApplicationsRepository
from backend.repositories.jobs import JobsRepository
from backend.repositories.resumes import ResumesRepository
from backend.repositories.users import UsersRepository


class DynamoDBRepositories:
    def __init__(self, users, jobs, resumes, applications, client):
        self.users = UsersRepository(users)
        self.jobs = JobsRepository(jobs)
        self.resumes = ResumesRepository(resumes)
        self.applications = ApplicationsRepository(applications, client, resumes)
