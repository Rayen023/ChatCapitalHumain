import streamlit as st

from config import Config

DEBUGGING = Config.is_debugging()


def show_schema_in_sidebar():
    """
    Displays, in the sidebar, the database tables, columns,
    foreign keys, exact-match format info (years, schools, types),
    the official 52 questions (with question IDs, texts, type IDs),
    plus additional info on Répartition des écoles and question distribution.
    """

    if DEBUGGING:

        st.sidebar.title("Database Schema and Values")  # --- TABLES ---
        with st.sidebar.expander("Table: schools"):
            st.write("**Columns**:")
            st.write("- school_id | Type: INTEGER")
            st.write("- school_name | Type: VARCHAR(100)")

        with st.sidebar.expander("Table: questionnaires"):
            st.write("**Columns**:")
            st.write("- questionnaire_id              | Type: VARCHAR(100)")
            st.write("- school_id                     | Type: INTEGER")
            st.write("- type_id                       | Type: INTEGER")
            st.write("- year                          | Type: INTEGER")
            st.write("- total_graduates               | Type: INTEGER")
            st.write("- questionnaire_completed       | Type: INTEGER")
            st.write("- percent_answered              | Type: DOUBLE PRECISION")
            st.write("- female_count                  | Type: INTEGER")
            st.write("- male_count                    | Type: INTEGER")
            st.write("**Foreign Keys**:")
            st.write("- questionnaires.type_id -> types.type_id")
            st.write("- questionnaires.school_id -> schools.school_id")

        with st.sidebar.expander("Table: types"):
            st.write("**Columns**:")
            st.write("- type_id | Type: INTEGER")
            st.write("- type    | Type: VARCHAR(100)")

        with st.sidebar.expander("Table: questions"):
            st.write("**Columns**:")
            st.write("- question_id   | Type: INTEGER")
            st.write("- question_text | Type: TEXT")
            st.write("- type_id       | Type: INTEGER")
            st.write("**Foreign Key**:")
            st.write("- questions.type_id -> types.type_id")

        with st.sidebar.expander("Table: responses"):
            st.write("**Columns**:")
            st.write("- response_id                  | Type: INTEGER")
            st.write("- questionnaire_id            | Type: VARCHAR(50)")
            st.write("- question_id                 | Type: INTEGER")
            st.write("- gender                      | Type: VARCHAR(1)")
            st.write("- response_option             | Type: VARCHAR(100)")
            st.write("- summed_students_responses | Type: INTEGER")
            st.write("**Foreign Keys**:")
            st.write("- responses.question_id -> questions.question_id")
            st.write("- responses.questionnaire_id -> questionnaires.questionnaire_id")

        # --- VALUES EXACT MATCH FORMAT ---
        st.sidebar.header("Values Exact Match Format")

        with st.sidebar.expander("Years"):
            st.write("From 2004 to 2019")

        with st.sidebar.expander("school_id : School Names"):
            st.write(
                """
    1: Aux quatre vents  
    2: Centre La Fontaine  
    3: Secondaire Népisiguit  
    4: Louis-Mailloux  
    5: Marie-Esther  
    6: Roland-Pépin  
    7: W.-A.-Losier
            """
            )

        with st.sidebar.expander("type_id : type"):
            st.write(
                """
    1: Questions Générales  
    2: SD-Renseignements Socio-Démographiques  
    3: ED- Éducation PostSecondaire  
    4: MT- Marché du travail  
    5: RE-Attente d'emploi / Recherche d'emploi / Sans emploi
            """
            )
        with st.sidebar.expander("Questions (Total: 52)"):
            st.write(
                """
                    - **QG:** 17 | 16-> 32  
                    - **SD:** 8 | 45->52
                    - **ED:** 10 | 1->10
                    - **MT:** 5 | 11->15
                    - **RE:** 12 | 33->44
                    """
            )
        with st.sidebar.expander(
            "Écoles (2004-2019) : Années non-participation | Années participation au questionnaire type 2 "
        ):
            st.write(
                """
                - **QPME (Marie-Esther):** 0 | 8 (2004–2008, 2010–2012)
                - **QCSCLF (Centre Lafontaine):** 1 (2013) | 8 (2004–2008, 2010–2012)
                - **QWAL (W. A.-Losier):** 0 | 8 (2004–2008, 2010–2012)
                - **QPRP (Roland-Pépin):** (2004 - 2013) | 0
                - **QAQV (Aux quatre vents):** (2004 - 2013) | 0
                - **QPLM (Louis-Mailloux):** 0 | 8 (2004–2008, 2010–2012)
                - **QESN (Secondaire Népisiguit):** (2004 - 2013) | 0
                """
            )


QUESTION_TOPICS = {
    1: "Parcours scolaire et projets",
    2: "Profil sociodémographique",
    3: "Études postsecondaires",
    4: "Marché du travail",
    5: "Recherche d’emploi",
}

SURVEY_QUESTIONS = (
    (3, "Q1: Dans quelle province canadienne ou ailleurs avez-vous étudié ?",
        """[
    '(Angleterre)', '(Québec)', '(Manitoba)', '(Non répondu)',
    '(Alberta)', '(Saskatchewan)', '(Colombie-Britannique)',
    '(Ontario)', '(France)', '(Île-du-Prince-Édouard)',
    '(Nouveau-Brunswick)', '(Nouvelle-Écosse)', '(Terre-Neuve)'
    ]""",
    ),
    (3, "Q2: Durant vos études quelles étaient vos sources de financement ?",
        """[
    'Bourse étudiants', 'Prêts étudiant', 'Économie personnelle', 'Travail à temps partiel',
    "Plan enregistré d'épargne-études", 'Autre', 'Travail à temps plein',
    'Prêts/bourse étudiant', 'Bourse étudiante', "Programme d'aide fédéral",
    'Travaillle à temps plein', "Plan enregistré d'épargnes-études",
    "Programme d'aide provincial", 'Travaille à temps partiel', 'Non répondu', 'Contribution des parents'
    ]""",
    ),
    (3, "Q3: Seriez-vous intéressé/e à faire un retour aux études ?",
        "['Non', 'Ne sais pas', 'Présentement aux études', 'Non répondu', 'Oui']",
    ),
    (3, "Q4: Existe-t-il des obstacles qui vous empêchent de poursuivre des études ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (3, "Q5: Seriez-vous intéressé/e à recevoir de l'information pour vous aider dans la poursuite de vos études ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (3, "Q6: Dans quel type d'institution avez-vous étudié ?",
        "['Universitaire', 'Non répondu', 'Collégial', 'École privée']",
    ),
    (3, "Q7: Quel était votre régime d'études ?",
        "['Temps plein', 'Non répondu', 'Temps partiel']",
    ),
    (3, "Q8: Quel était le niveau de votre programme d'études ?",
        """[
    'Troisième cycle ( doctorat )',
    'Deuxième cycle ( maîtrise )',
    'Premier cycle universitaire( bacc., certificat)',
    'Diplôme', 'Certificat', 'Non repondu',
    'Cours préparatoire ( 13e année )',
    'Sciences de la santé',
    'Non répondu'
    ]""",
    ),
    (3, "Q9: Dans quel domaine d'études étiez-vous inscrit/e ?",
        """[
    'Mathématiques, informatique et sciences physiques',
    'Professions de la santé et technologies connexes',
    'Commerce, gestion et administration des affaires',
    'Beaux-arts et arts appliqués',
    'Lettres, sciences humaines et disciplines connexes',
    'Enseignement, loisirs et orientation',
    'Sciences sociales et disciplines connexes',
    'Non repondu',
    'Génie et sciences appliquées',
    'Sans spécialisation',
    'Non répondu',
    'Techniques et métiers des sciences appliquées'
    ]""",
    ),
    (3, "Q10: Avez-vous complété vos études ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (4, "Q11: Dans quelle province canadienne ou autre pays travaillez-vous ?",
        """[
    '(Angleterre)', '(Québec)', '(Manitoba)', '(Non répondu)', '(Territoires-du-Nord-Ouest)',
    '(Alberta)', '(Saskatchewan)', '(Colombie-Britannique)', '(Nunavut)', '(Ontario)',
    '(France)', '(Île-du-Prince-Édouard)', '(Nouveau-Brunswick)', '(Suisse)', '(Nouvelle-Écosse)',
    '(Terre-Neuve)'
    ]""",
    ),
    (4, "Q12: Envisagez-vous de changer d'emploi dans la prochaine année ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (4, "Q13: Quelle est la principale raison pour laquelle vous envisagez de changer d'emploi ?",
        """[
    "Je veux travailler plus près de chez moi",
    "J'ai besoin d'un changement",
    "Mon travail actuel ne correspond pas à mon expérience et à ma formation",
    "Je travaille à temps plein et je préférerais travailler à temps partiel",
    "Je recherche la sécurité d'emploi",
    "Je désire retourner aux études"
    ]""",
    ),
    (4, "Q14: Dans quelle région de la province travaillez-vous ?",
        """[
    'Nord-Est', 'Ouest', 'Nord', 'Nord-Ouest', 'Sud', 'Autre',
    'Centre', 'Est', 'Non Répondu', 'Sud-Est', 'Non répondu',
    'Sud-Ouest', 'non répondu'
    ]""",
    ),
    (4, "Q15: Dans quelle catégorie de profession ou métier travaillez-vous ?",
        """[
    'Commerce de détail',
    'Arts, spectacles et loisirs',
    'Fabrication',
    'Services professionnels, scientifiques et technique',
    'Agriculture, forestierie, pêche et chasse',
    "Services admistratifs, services de soutien, services de gestion de déchets et d'assainissement",
    'Finance et assurances ',
    'Commerce en gros',
    "Insdustrie de l'information - industrie culturelle",
    'Transport et entreposage',
    'Non répondu',
    'Services publiques',
    'Hébergement et services de restauration',
    "Gestion de sociétés et d'entreprises",
    'Autre services (sauf administration publique)',
    "Services d'enseignement",
    'Soins de santé et assistance sociale',
    'Extraction minière, extraction de pétrole et de gaz ',
    'Services immobiliers, service de location',
    'Construction',
    'Administration publiques'
    ]""",
    ),
    (1, "Q16: Indiquez les deux cours que vous avez les plus appréciés durant votre secondaire",
        """[
    '46. Sciences familiales', "45. Sc. De l'environnement", '52. Technologie', '18. Droit',
    '22. Éducation coopérative', '36. IPEJ', '49. Sciences sociales', '10. Biologie', '29. Français',
    '39. Mécanique des moteurs', "35. Intro. Science de l'info.", '48. Sciences humaines',
    '50. Systèmes mécaniques', '14. Chimie', '42. Physique', '47. Sciences générales', '37. Leadership',
    "54. Trait. De l'information", '3. Alimentation et nutrition', '44. Saisie sur clavier', '12. Braille Nameth',
    '20. Éduc. Du consommateur', '5. Anglais', '53. Textiles et habillement', '9. Atelier de métaux', '2. Agriculture',
    '40. Menuiserie', '19. Économie', '6. Art dramatique', '33. Informatique appliqué', '1. Act.Quot.(handicap vis.)',
    '43. Relations familiales', '11. Braille abrégé', '13. Charpenterie', '30. Géographie', '28. Formation personnelle',
    '17. Développement humain', '15. Comptabilité', '27. Espagnol', '51. Techno. (handicap visuel)', '26. Entreprenariat',
    '7. Arts Industriels', '34. Initiation au travail', '41. Musique', '25. Électronique', '24. Électricité', '31. Histoire',
    '32. Informatique', '38. Mathématiques', '8. Arts visuels', '16. Dessin industriel', '4. Allemand',
    '21. Éducation aux valeur', '23. Éducation physique'
    ]""",
    ),
    (1, "Q17: Sur le plan de vos relations avec les autres élèves, êtes-vous satisfait/e de votre séjour au secondaire ?",
        "['Satisfait/e', 'Très insatisfait/e', 'Insatisfait/e', 'Non répondu', 'Très satisfait/e']",
    ),
    (1, "Q18: Sur le plan de vos relations avec le personnel de l'école, êtes-vous satisfait/e de votre séjour au secondaire ?",
        "['Satisfait/e', 'Très insatisfait/e', 'Insatisfait/e', 'Non répondu', 'Très satisfait/e']",
    ),
    (1, "Q19: Que prévoyez-vous faire en septembre prochain ?",
        """[
    'Marché du travail', 'Année sabbatique ', 'Programmes jeunesse', 'Ligne de hockey',
    'Formation professionnelle ', 'Retours aux études secondaires', 'Voyage pour Missionnaire ',
    'Cégep ', 'Études collégiales ', 'Ne sais pas ', 'Non répondu', 'Voyager ', 'Études universitaires',
    'Écoles des pêches ', 'Indécis du domaine souhaiter ', 'Programme jeunesse',
    'Cours se donne seulement aux 2 ans ', 'Pas assez de bonnes notes', 'Cours par correspondance ',
    'Armée'
    ]""",
    ),
    (1, "Q20: Indiquez dans quel domaine vous avez l'intention de poursuivre vos études postsecondaires ?",
        """[
    'Mathématiques, informatique et sciences physiques',
    'Sciences agricoles et biologiques et services de la nutrition et de l&rsquo;alimentation',
    'Professions de la santé et technologies connexes',
    'Commerce, gestion et administration des affaires',
    'Beaux-arts et arts appliqués',
    'Lettres, sciences humaines et disciplines connexes',
    'Enseignement, loisirs et orientation',
    'Sciences sociales et disciplines connexes',
    'Génie et sciences appliquées',
    'Sans spécialisation',
    'Non répondu',
    'Techniques et métiers des sciences appliquées'
    ]""",
    ),
    (1, "Q21: Est-ce que les services d'orientation que vous avez utilisés ont répondu à vos besoins ?",
        "['Pas utilisés', 'Peu', 'Bien', 'Pas du tout', 'Très bien', 'Non répondu']",
    ),
    (1, "Q22: À la fin de vos études postsecondaires, si vous aviez une offre d'emploi dans la Péninsule acadienne, est-ce que vous l'accepteriez ?",
        "['Non', 'Non répondu', 'Je ne sais pas', 'Oui']",
    ),
    (1, "Q23: Lorsque vous aurez terminé vos études postsecondaires, indiquez où vous prévoyez travailler ?",
        """[
    '4. Charlotte (N.-B.)', '19. Nouvelle-Écosse', '20. Ontario', '26. Yukon', '35. Canada',
    '17. IPE', '31. Autre', '11. Restigouche (N.-B.)', '24. Alberta', '27. Territoire du Nord-Ouest',
    '16. York (N.-B.)', '33. Autre(s) province(s)', '23. Saskatchewan', '6. Kent (N.-B.)',
    '1. Dans la Péninsule acadienne', '32. Nouveau-Brunswick', '12. Sunbury (N.-B.)', '2. Albert (N.-B.)',
    '10. Queens (N.-B.)', '21. Québec', '18. Terre-Neuve', '3. Carleton (N.-B.)', '9. Northumberland (N.-B.)',
    '7. Kings (N.-B.)', '30. Angleterre', '29. France', '8. Madawaska (N.-B.)', '14. Victoria (N.-B.)',
    '28. État-Unis', '13. Saint-Jean (N.-B.)', '22. Manitoba', '5. Gloucester (N.-B.)', '15 Westorland (N.-B.)',
    '34. Autre(s) pays', '25. Colombie-Britanique'
    ]""",
    ),
    (1, "Q24: Indiquez le nom de l'institution que vous pensez fréquenter l'an prochain ?",
        """[
    'Université de Sherbrooke', 'University Mount Allison', 'Notre-Dame-de-Foy', 'Université Western',
    'Recording Arts Canada', 'Oulton College', 'CITÉ COLLÉGIALE', 'Eastern College', 'MEDES Institutes',
    'SALON CAROUSSEL', 'Université de Moncton - campus Moncton', 'NDI', 'Université Laval',
    'Académie de Police (Régina)', 'CCNB (PA)', 'UNIVERSITE LAVAL', 'NBCC Miramichi Campus', 'CCNB MIRAMICHI',
    'Nav Canada', 'College de la Garde Cotière Canadienne', 'Université St-Francis Xavier', 'ESSENCE INSTITUT',
    'UNIVERSITÉ DE MONTRÉAL', 'École de coiffure Rose-Hélène', 'Autre', 'CCNB Moncton', 'OULTON COLLEGE',
    '2. Bourses étudiantes', '4. Économie personnelle', 'ACADEMY OF LEARNING MIRAMICHI', 'Brenda dog grooming',
    'Académie paramédicale de lAtlantique', 'Universdad de Boenos', 'NAIT', '1. Prêt étudiant',
    "UNIVERSITÉ D'OTTAWA", 'UNIVERSITÉ STE-ANNE', 'CCNB (Bathurst)', 'ÉCOLE DES PÊCHES', 'THE ART INSTITUTE OF TORONTO',
    '6. Autre', 'MEMORIAL UNIVERSITY', 'St-Thomas University', 'Cégep', 'Université d Acadia', 'COLLÈGE LASALLE',
    "École nationale opération de machinerie lourde", 'Université de Guelph', 'Mount Allison', 'Académie La Coupe Plus',
    'CCNB (Campbelton)', 'Université de Moncton - campus Edmunston', 'Université McGill', 'COLLÈGE BORÉAL',
    'College de technologie forestiere des Maritimes', 'COLLÈGE MILITAIRE ROYAL DU CANADA', 'CCNB Campbellton-Cours distance',
    'Centre de formation de la Haute-Gaspésie', 'Institut humanitaire', 'University of Mobile',
    'Le Collège Atlantic de Massage thérapeutique', 'centre de formation professionnelle , Trois Rivières. qc',
    'CRIF', 'Université de Montréal', 'CCNB (Edmunston)', 'CCNB (Autre)', 'CITE COLLÉGIALE',
    "Dalhousie  University", "Université St Mary's", "ECOLE DES MÉTIERS DE L'INDUSTRIE DE LA CONSTRUCTION",
    "INST. TECH.D'AGROALIMENTAIRE", "Université de l'Ile du Prince Edouard", '3. Contribution des parents',
    'Campus Notre Dame de Foy', 'NBCC MONCTON', 'UCAM', 'Université de Moncton - campus Bathurst',
    "Université du Nouveau-Brunswick", 'Université de Concardia', 'CCNB Fredericton',
    'Collège Acadie, Université Ste-Anne', 'Amor Esthétique', 'Université Hearst',
    'Maritime College of forest technololgy', 'ÉCOLE DE COIFFURE DE LA PÉNINSULE', 'UNIVERSITÉ LAURENTIENNE',
    'UNIVERSITÉ DE MONCTON(CAMPUS DE SHIPPAGAN ET MONCTON)', "École National du Théatre du Canada", 'Da Vinci College',
    'Cégep de Ste Foy', 'Université de Moncton - campus Shippagan', 'Université de Toronto, campus St-George',
    'Institut Maritime du Québec', 'JON RAYMOND', 'MEDES', 'Université du Québec',
    'Collège Atlantique de massages thérapeutique', 'CEGEP DE LAPOCATIÈRE', 'Amoura Esthetic',
    '5. Travail à temps partiel', 'Non répondu', 'CCNB (Dieppe)', 'St Thomas University',
    'Université du Canadienne', "BRENDA'S ACADEMY OF PROFESSIONNAL DOG GROOMING", 'Holland College',
    'Université de Dalhousie', 'NBCC', 'Université libre de Bruxelles', 'Medavie HealtEd',
    'Complexe Capital Hélicoptère', 'NBCC Monction', 'Bathurst Hair academy', 'Collège Merici', 'UNB',
    'Cégep de Rimouski'
    ]""",
    ),
    (1, "Q25: Durant vos études postsecondaires, quelles seront vos sources de financement ?",
        """[
    '3. Contribution des parents', '2. Bourses étudiantes', '4. Économie personnelle',
    '1. Prêt étudiant', '5. Travail à temps partiel', '6. Autre'
    ]""",
    ),
    (1, "Q26: Quel moyen de transport local pensez-vous utiliser le plus régulièrement pendant votre première année d'études ?",
        """[
    '11. Covoiturage', '10. Taxi', '7. Voiture frère/sœur',
    '3. Voiture de mes parents', '1. À pied', '8. Transport en commun',
    '2. Ma propre voiture/motocyclette', '6. Métro', '5. Autobus', '12. Autre',
    '9. Bicyclette', '6. Autre', "4. Voiture d'un ami/e ami/e"
    ]""",
    ),
    (1, "Q27: Quelle est la raison pour laquelle vous ne prévoyez pas poursuivre des études postsecondaire ?",
        """[
    'Accès au marché du travail', 'Peur de ne pas réussir', 'Cours non disponible',
    'Aucune idée du domaine à choisir', 'Manque d’intérêt pour les études/formation',
    'Je travaille ou prévois travailler', 'Autre', 'Prendre un an', 'Armée', 'Problèmes monétaires',
    'Non répondu'
    ]""",
    ),
    (1, "Q28: Depuis septembre dernier, avez-vous occupé un emploi rénuméré ?",
        """[
    '5. Autres', '1. Non', "4. à l'occasion (ex. 1-2 fois par semaine)",
    '2. Temps partiel fin de semaine', '3. Temps partiel à la semaine'
    ]""",
    ),
    (1, "Q29: Est-ce que le fait de terminer votre 12e année est important pour vous ?",
        "['Important', 'Peu important', 'Pas du tout important', 'Très important', 'Non répondu']",
    ),
    (1, "Q30: En général, quels sont vos résultats scolaires en 10e 11e et 12e année ?",
        "['de 81 % à 94 %', 'de 56 % à 65 %', 'de 95 % à 100 %', 'moins de 55 %', 'de 66 % à 80 %', 'Non répondu']",
    ),
    (1, "Q31: En général, vos cours sont de quel niveau scolaire ?",
        "['Adaptation scolaire', 'PCE', 'Régulier', 'Compétences essentielles', 'Choix', 'Non répondu', 'Modifié']",
    ),
    (1, "Q32: En général, êtes-vous satisfait/e de vos résultats scolaires ?",
        "['Satisfait/e', 'Très insatisfait/e', 'Insatisfait/e', 'Non répondu', 'Très satisfait/e']",
    ),
    (5, "Q33: Présentement êtes-vous en attente ou à la recherche d'emploi ?",
        """[
    "Recherche d'emploi", 'Non', "Attente d'emploi", 'Non répondu', 'Oui'
    ]""",
    ),
    (5, "Q34: Au cours des 2 dernières années, combien d'employeurs avez-vous eus ?",
        "['Un', 'Aucun', 'Plus de deux', 'Non répondu', 'Deux']",
    ),
    (5, "Q35: Au cours des deux dernières années, combien de mois d'expérience de travail avez-vous accumulés ?",
        "['Moins de 6 mois', '12 à 18 mois', '18 à 24 mois', '6 à 12 mois', 'Non répondu']",
    ),
    (5, "Q36: Depuis combien de temps êtes-vous sans emploi ?",
        "['Moins de 6 mois', 'Plus de 2 ans', '1 à 2 ans', '6 à 12 mois', 'Non répondu']",
    ),
    (5, "Q37: Quelle est la principale raison pour laquelle vous n'avez pas travaillé durant cette période ?",
        """[
    "Attente d'un rappel au travail après mise à pied", 'Invalidité', 'Accidenté',
    "Rémunération insuffisante pour quitter l'A-S ou A-E", 'Changement de propriétaire',
    'Chômage / travail saisonnier', 'Déménagement', 'Pas de voiture', 'Conflit de travail',
    'Incapacité de trouver un emploi lié à ma formation', 'Accouchement', "Attente du début d'un emploi",
    'Chômage de quelques semaines', 'Retour aux études', 'Responsabilité personnelles ou familiales',
    'Non répondu', 'Maladie'
    ]""",
    ),
    (5, "Q38: Seriez-vous intéressé/e par une expérience de travail dans votre communauté ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (5, "Q39: Seriez-vous intéressé à recevoir des l'information concernant une expérience de travail dans votre communauté ?",
        "['Non', 'Non répondu', 'Oui']",
    ),
    (5, "Q40: Êtes-vous disponible pour travailler maintenant ?",
        "['Non', 'Non répondu', 'Oui']",
    ),
    (5, "Q41: Quel type d'emploi recherchez-vous ?",
        """[
    'Commerce de détail', 'Arts, spectacles et loisirs', 'Fabrication',
    'Services professionnels, scientifiques et technique',
    'Agriculture, forestierie, pêche et chasse',
    "Services admistratifs, services de soutien, services de gestion de déchets et d'assainissement",
    'Finance et assurances ', 'Commerce en gros',
    "Insdustrie de l'information - industrie culturelle",
    'Transport et entreposage', 'Non répondu', 'Services publiques',
    'Hébergement et services de restauration', "Gestion de sociétés et d'entreprises",
    'Autre services (sauf administration publique)', "Services d'enseignement",
    'Soins de santé et assistance sociale', 'Extraction minière, extraction de pétrole et de gaz ',
    'Construction', 'Administration publiques'
    ]""",
    ),
    (5, "Q42: Dans quelle province canadienne ou autre pays aimeriez-vous travailler ?",
        "['Alberta', 'Saskatchewan', 'Autre', 'Colombie-Britanique', 'Ontario', 'Terre-Neuve', 'Nouveau-Brunswick', 'Québec', 'Non répondu', 'non répondu']",
    ),
    (5, "Q43: Dans quelle région de la province aimeriez-vous travailler ?",
        "['Nord-Est', 'Saskatchewan', 'Nord', 'Sud-ESt', 'Nord-Ouest', 'Sud', 'Colombie-Britannique', 'Autre', 'Terre-Neuve', 'Nouveau-Brunswick', 'Sud-Est', 'Non répondu', 'Sud-Ouest']",
    ),
    (5, "Q44: Avez-vous eu un emploi au cours des 2 dernières années ?",
        "['Non répondu', 'Non', 'Oui']",
    ),
    (2, "Q45: Depuis combien d'années demeurez-vous à l'extérieur de la Péninsule acadienne ?",
        "['moins d\\'un an', 'Deux ans', 'Un an', 'Trois ans', 'Plus de quatre', 'Non répondu', 'Quatre ans']",
    ),
    (2, "Q46: Pour quelle raison avez-vous quitté la Péninsule acadienne ?",
        "['Travail', 'Non répondu', 'Étude', 'Autre']",
    ),
    (2, "Q47: Avez-vous l'intention de vous établir dans la Péninsule acadienne au cours des cinq prochaines années ?",
        "['Non répondu', 'Non', 'Ne sais pas', 'Oui']",
    ),
    (2, "Q48: Quel est votre niveau d'éducation le plus élevé ?",
        """[
    'Formation personnelle', 'Secondaire (12 ième année)', 'Secondaire', 'Secondaire non-complété',
    'DEG non-complété', 'Universitaire (baccalauréat)', 'non répondu', 'Formation professionnelle',
    'Universitaire (Doctorat)', 'Non répondu', 'Collégial', 'Universitaire (Maîtrise)',
    'DESPA complété', 'DESPA non complété', 'Universitaire (Baccalauréat)', 'DESPA Complété',
    'DEG complété', 'Secondaire (12 ième complété)', 'Autre'
    ]""",
    ),
    (2, "Q49: Que consirérez-vous comme étant votre principale occupation en ce moment ?",
        """[
    "Recherche d'emploi / sans emploi", 'Termine mes études secondaires', 'Études universitaires',
    'Formation professionnelle ', 'Retours aux études secondaires', "Recherche d'emploi",
    "Recherche d'emploi / Sans emploi", 'Autre', 'Marché du travail', 'Armée', 'Programme jeunesse',
    'Non répondu', 'Termine mes études postsecondaires', 'non répondu'
    ]""",
    ),
    (2, "Q50: Quel est votre état civil présentement ?",
        "['Divorcé/e', 'Veuf / veuve', 'Célibataire', 'Marié/e', 'Conjoint/e de fait', 'Séparé/e', 'Non répondu']",
    ),
    (2, "Q51: De quelle localité de la Péninsule acadienne êtes-vous originaire ?",
        """A very long list of localities (over 300 entries), including:
    'AIRDRIE', 'ROBICHAUD SETTLEMENT', 'POINTE-A-BOULEAU', 'ANSE-BLEUE', 'Granby', ... 'BELLEDUNE', ... 'BATHURST', ...
    'NON RÉPONDU', 'Quispamsis', ... 'MONCTON', ... 'BELLEDUNE', 'SAINT-SAUVEUR', ... etc.
    (Refer to original data for the complete list.)
    """,
    ),
    (2, "Q52: Où demeurez-vous présentement ?",
        "['Péninsule acadienne', 'Ailleurs au N.-B.', 'Ailleurs au Canada', 'Dans un autre pays', 'Non répondu']",
    ),
)


def show_questions_in_sidebar():
    codebook = st.expander("Consulter le questionnaire", key="survey_codebook", on_change="rerun")
    if codebook.open:
        with codebook:
            topic = st.selectbox(
                "Thème du questionnaire",
                options=list(QUESTION_TOPICS),
                format_func=lambda value: QUESTION_TOPICS[value],
            )
            choices = {question: options for group, question, options in SURVEY_QUESTIONS if group == topic}
            question = st.selectbox("Question", list(choices))
            if question:
                st.write("**Réponses possibles**")
                st.text(choices[question].strip())
