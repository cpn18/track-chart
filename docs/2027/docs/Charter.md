 
PiRail Playback - Agile Charter
Stakeholders
Development team members (and their responsibilities)
-	Andrew Bailey – Computer Science
o	Understand data flow from Simulator to Analyzer to Web Server to User Application
o	Understand how Web Server acts as a web proxy for the APIs
o	Data visualization
o	simulation development
-	Grey Cole – Computer Science
o	Understand data flow from Simulator to Analyzer to Web Server to User Application
o	Understand how Web Server acts as a web proxy for the APIs
o	Design and implement the playback API and web page
-	Parker Hertigan – Information Technology
o	Design and implement the playback API and web page
o	Understand how Web Server acts as a web proxy for the APIs
o	Product testing with end users
-	Theo Kanteres – Information Technology[KN1.1]
o	Design and implement the playback API and web page
o	Understand how Web Server acts as a web proxy for the APIs
o	Product testing with end users
-	Kaitlyn Newton – Analytics & Data Sci: Data Science 
o	Data visualization
o	Backend simulation development
o	Product testing with end users and data collection
Product Owner
-	Jonathan Miner
Scrum Master:
-	David Benedetto
 
Problem Statement
-	Railroads face challenges related to inspection and maintenance, which require expensive data collection tools and extensive time commitments to maintain miles of track. This testing must be completed in challenging conditions as well, including dangerous weather conditions. This creates challenges related to testing software when workers are unable to test in the field, so workers are in need of a way to simulate software testing.

Product Vision
-	PiRail is budget-friendly, performing data collection using single-board computers, low-cost sensors, and open-source software. Our vision is to expand upon the tools already developed for PiRail to create a simulation that allows testing to be performed on railroads in unsafe conditions without requiring a person to be at risk of harm, as well as have playback functionality to view previous events for analysis.

MOV – Measurable Organizational Value
-	This project aims to improve the efficiency and safety of railroad track inspections by developing a user-friendly interface and robust simulation tools for data analytics and testing in unsafe conditions. The project will provide a simulation capable of reducing strain from weather and time constraints that suit the needs of the sponsor, as well as the users of the product, by April 2027.
Deliverables/Responsibilities
-	Investigation
o	Review prior research and design
§	Create current summary of usability issues
§	Access remote test bed
o	Set up reposition
-	Simulator CONOPS
o	Update preexisting data simulation tool
§	Allow for addition of noise and injection of faults
o	Understand data flow from Simulator to Analyzer to Web Server to User Application
-	Playback
o	Understand how Web Server acts as a web proxy for the APIs
o	Update Analyzer to “reset” when data playback resets
o	Design and implement the playback API and web page
§	Add play, pause, and stop functionality
§	Allow for data file management and selection
§	Allow users to change playback rate of speed
§	Add time and mileage constraints to the playback
-	Testing / Improvements
o	Test user interface with end-users
o	Improvements based on test data


MVP
Further develop an already existing user interface to collect and simulate data, with controllable playback features.  At its current and future state, PiRail is a not-for-profit product and is delivered to the consumer through a publicly available GitLab repository. The minimal capability of the project is to get play, pause, stop, speed adjust, and file upload in the playback functional and 100% completion of simulator web-interface with playback capability. The stretch goal of the project is to develop the simulation environment.
Work
In Scope	
	Update of preexisting simulation tools to allow for the addition of noise and abnormal measurements to ensure the accuracy of the simulation with real-world data.
	Add functionality to allow for playback of data, with the ability to start, pause, identify position by time and mileage, and control the playback speed.
Out of Scope
	Data collection with the LiDAR camera.
	Developing system for video collection that functions in all weather conditions.
Risks[KN2.1]
	Time constraints may reduce the amount of work that is able to be completed for this project.
o	We will focus on the most important aspects of functionality first, ensuring that the key parts of the project are completed by the end of the year.
	Working on a single branch in GitLab can be messy and can risk loss of progress if not handled carefully.
o	Our team will mitigate this by coming up with a plan on how to commit to the repo and when it is safe to merge a commit to the main development branch.
o	Our team will also write meaningful commit messages to give a relevant insight into the repo status at any given point.
	Misunderstanding tasks can stall progress and cause unnecessary confusion.
o	We will ensure each team member is aware of the task they are responsible for per sprint.
o	We will check in with each other during the sprint to ensure there are no blockers preventing the team from meeting deadlines.
	Keeping the project budget-friendly may reduce the resources available to the team.
o	We will find ways to use budget-friendly options, even if they may increase the development complexity.


Measures of Success
	All of the functions of play, pause, stop, speed adjust, and file upload in the playback are functional.
	80% satisfaction score on end-user survey.
	100% completion of simulator web-interface with playback capability.
	Partial completion of the simulation development, although the exact amount completed is unknown, as this is the secondary focus of the project.
 
					 
PiRail Playback - Roadmap
Description of POC – Proof of Concept
This semester, we will further develop an already existing user interface to collect and simulate data, with controllable playback features. The minimal capability of the project is to get all the playback functionalities working. These include play, pause, stop, fast forward, rewind, and speed adjustments, as well as several other features. Once the playback functionalities are working, this project will be deemed viable. The stretch goal of the project is to develop the simulation environment, allowing for the injection of complex data to more accurately represent the real world.

Description of Epics
1.	Develop Understanding of Previous Work
	In this epic, we will work to analyze and understand the work done by previous PiRail groups. We will understand the data flow between simulator and web interface. We will take a field trip to see data collection in action. We will look in the previous codebase to see what features need to be worked on and what needs to be added. We will become familiar with React as previously developed. We will develop a mockup of the Simulator Control screen. We will discover what needs to be done to add a Simulator API endpoint.
2.	Develop Playback Controls
	In this epic, we will work on adding functionalities to the Playback feature of PiRail. We will code start, stop, and pause functionality.
We will find a way to have analyzer reset when playback resets. We will adjust the UI to allow interactive data file management for the user and adjustments to playback speed. We will also add time and mileage constraints to the playback.
3.	Develop Simulation
	In this epic, we will work on developing the simulation feature of PiRail. Working from the codebase that already exists, we will add functionality to create more realistic data and analyze models used. Specifically, we want to be able to inject noise and faults into the data.
4.	Create URC Poster
	In this epic, we will create a poster for the URC, deciding on key areas of work to highlight. We will analyze and discuss the problem of testing with synthetic data and how we might present this problem at the URC. We will also perform an analysis of speed, space, and complexity for all algorithms chosen.

GitLab Screenshot
 
