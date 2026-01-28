"""Tests for delivery and packaging"""

import pytest
import zipfile
import io
from src.core.delivery import (
    DeliveryPackage,
    PackageBuilder,
)


class TestDeliveryPackage:
    """Test DeliveryPackage dataclass"""

    def test_get_file_list(self):
        """Test getting combined file list"""
        from datetime import datetime

        package = DeliveryPackage(
            project_name="test_project",
            milestone_id="M1",
            files={"main.py": "print('hello')", "utils.py": "pass"},
            test_files={"test_main.py": "def test(): pass"},
            created_at=datetime.now(),
            metadata={},
        )

        files = package.get_file_list()
        assert len(files) == 3
        assert "main.py" in files
        assert "test_main.py" in files

    def test_get_total_lines(self):
        """Test total lines calculation"""
        from datetime import datetime

        package = DeliveryPackage(
            project_name="test",
            milestone_id="M1",
            files={
                "main.py": "line1\nline2\nline3",
                "utils.py": "line1\nline2",
            },
            test_files={},
            created_at=datetime.now(),
            metadata={},
        )

        assert package.get_total_lines() == 5


class TestPackageBuilder:
    """Test PackageBuilder class"""

    def test_create_package(self):
        """Test package creation"""
        builder = PackageBuilder()

        package = builder.create_package(
            project_name="TestProject",
            milestone_id="M1",
            milestone_description="Test milestone",
            code_files={"main.py": "print('hello')"},
            test_code="def test(): pass",
        )

        assert package.project_name == "TestProject"
        assert package.milestone_id == "M1"
        assert "main.py" in package.files
        assert "test_suite.py" in package.test_files

    def test_generate_readme(self):
        """Test README generation"""
        builder = PackageBuilder()

        package = builder.create_package(
            project_name="MyProject",
            milestone_id="M1",
            milestone_description="First milestone",
            code_files={"main.py": "pass"},
            test_code="",
        )

        readme = builder.generate_readme(package)
        assert "MyProject" in readme
        assert "M1" in readme
        assert "main.py" in readme

    def test_create_zip(self):
        """Test zip file creation"""
        builder = PackageBuilder()

        package = builder.create_package(
            project_name="ZipTest",
            milestone_id="M1",
            milestone_description="Test",
            code_files={
                "main.py": "print('hello')",
                "utils.py": "def helper(): pass",
            },
            test_code="import pytest\ndef test_main(): pass",
        )

        zip_bytes = builder.create_zip(package)

        # Verify it's a valid zip
        zip_buffer = io.BytesIO(zip_bytes)
        with zipfile.ZipFile(zip_buffer, 'r') as zf:
            names = zf.namelist()
            assert "src/main.py" in names
            assert "src/utils.py" in names
            assert "tests/test_suite.py" in names
            assert "README.md" in names

    def test_generate_requirements(self):
        """Test requirements.txt generation"""
        builder = PackageBuilder()

        package = builder.create_package(
            project_name="ReqTest",
            milestone_id="M1",
            milestone_description="Test",
            code_files={
                "main.py": "import requests\nimport numpy as np",
            },
            test_code="import pytest",
        )

        requirements = builder._generate_requirements(package)
        assert "requests" in requirements
        assert "numpy" in requirements
        assert "pytest" in requirements

    def test_no_stdlib_in_requirements(self):
        """Test that stdlib modules are excluded"""
        builder = PackageBuilder()

        package = builder.create_package(
            project_name="StdlibTest",
            milestone_id="M1",
            milestone_description="Test",
            code_files={
                "main.py": "import os\nimport sys\nimport json",
            },
            test_code="",
        )

        requirements = builder._generate_requirements(package)
        assert "os" not in requirements
        assert "sys" not in requirements
        assert "json" not in requirements
